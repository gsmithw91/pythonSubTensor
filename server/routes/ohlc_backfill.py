from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

from flask import Blueprint, jsonify, request, current_app

from config.logging_config import get_logger
from server.service_hub import get_ohlc_service


bp_ohlc = Blueprint("ohlc_backfill", __name__, url_prefix="/api/services/ohlc")
logger = get_logger("routes.ohlc_backfill", extra={"service": "routes.ohlc_backfill"})


def _import_tools_or_503():
    try:
        from tools.tools_subnet import save_multi_subnet_ohlc_last_hours_csv, save_all_subnets_ohlc_data
        from tools.tools_database import merge_csv_files_to_database
        from tools.subnetTools import fetch_multi_subnet_ohlc_backfill, fetch_subnet_ohlc_time_range
        return save_multi_subnet_ohlc_last_hours_csv, save_all_subnets_ohlc_data, merge_csv_files_to_database, fetch_multi_subnet_ohlc_backfill, fetch_subnet_ohlc_time_range
    except Exception as e:  # noqa: BLE001
        logger.error(f"Direct tools not available: {e}")
        return None, None, None, None, None


@bp_ohlc.post("/backfill")
def ohlc_backfill():
    """Manual backfill endpoint: fetch OHLC for subnets or all, with optional DB merge and snapshot copy."""
    s_multi, s_all, merge_db, enhanced_multi, enhanced_single = _import_tools_or_503()
    if not all([s_multi, s_all, merge_db]):
        return jsonify({"success": False, "error": "Direct tools not available"}), 503
    try:
        import shutil

        data = request.get_json(force=True) or {}
        netuids = data.get('netuids')
        hours = int(data.get('hours_from_end') or 1)
        res = str(data.get('res') or '1m')
        parallelism = int(data.get('parallelism') or 4)
        merge_to_db = bool(data.get('merge_to_db', True))
        snapshot = bool(data.get('snapshot', True))

        svc = get_ohlc_service()
        default_max = getattr(svc, 'max_subnet_id', 128)
        default_db = getattr(svc, 'db_path', str(Path(current_app.root_path).parents[1] / 'data' / 'market_data.db'))
        default_snapshot_dir = getattr(svc, 'snapshot_dir', str(Path(current_app.root_path).parents[1] / 'data' / 'servicesnapshots'))
        max_subnet_id = int(data.get('max_subnet_id') or default_max)
        db_path = str(data.get('db_path') or default_db)
        snapshot_dir = str(data.get('snapshot_dir') or default_snapshot_dir)

        ts = datetime.now().strftime('%Y%m%d_%H%M%S')
        file_paths: List[str] = []
        total_rows = 0
        if isinstance(netuids, list) and netuids:
            filename_template = data.get('filename_template') or f'manual_subnet_{{netuid}}_ohlc_{res}_{hours}h_{ts}.csv'
            payload = {
                'netuids': netuids,
                'hours_from_end': hours,
                'res': res,
                'filename_template': filename_template,
                'parallelism': parallelism,
                'window_seconds': 7*24*3600,
            }
            result = s_multi.invoke(payload) if hasattr(s_multi, 'invoke') else s_multi(**payload)  # type: ignore[misc]
            if not result.get('success', True):
                return jsonify({'success': False, 'error': result.get('error', 'backfill failed')}), 500
            for r in result.get('results', []) or []:
                if r.get('file_path'):
                    file_paths.append(r['file_path'])
                total_rows += int(r.get('rows_written') or 0)
        else:
            payload2 = {
                'hours_from_end': hours,
                'res': res,
                'max_subnet_id': max_subnet_id,
                'filename_prefix': 'manual',
                'batch_size': int(data.get('batch_size') or 20),
                'enable_retry_logic': True,
            }
            result = s_all(**payload2)  # type: ignore[misc]
            if not result.get('success', True):
                return jsonify({'success': False, 'error': result.get('error', 'backfill failed')}), 500
            file_paths = result.get('collection_summary', {}).get('file_paths', []) or []
            total_rows = int(result.get('total_rows_collected') or 0)

        imported_rows = 0
        if merge_to_db and file_paths:
            merge_res = merge_db.invoke({
                "csv_files": file_paths,
                "db_path": db_path,
                "table_name": "subnet_ohlc_minute",
                "merge_strategy": "append",
            }) if hasattr(merge_db, 'invoke') else merge_db(csv_files=file_paths, db_path=db_path, table_name="subnet_ohlc_minute", merge_strategy="append")  # type: ignore[misc]
            if not merge_res.get('success', True):
                logger.warning(f"Backfill DB merge failed: {merge_res.get('error')}")
            else:
                imported_rows = int(merge_res.get('total_rows') or 0)

        if snapshot and file_paths:
            base = Path(snapshot_dir)
            base.mkdir(parents=True, exist_ok=True)
            out_dir = base / f"manual_ohlc_{ts}"
            out_dir.mkdir(parents=True, exist_ok=True)
            for fp in file_paths:
                try:
                    shutil.copy2(fp, out_dir / Path(fp).name)
                except Exception as e:  # noqa: BLE001
                    logger.warning(f"Backfill snapshot copy failed for {fp}: {e}")

        return jsonify({
            'success': True,
            'parameters': {
                'netuids': netuids,
                'hours_from_end': hours,
                'res': res,
                'max_subnet_id': max_subnet_id,
                'merge_to_db': merge_to_db,
                'snapshot': snapshot,
                'db_path': db_path,
                'snapshot_dir': snapshot_dir,
            },
            'files': len(file_paths),
            'rows': total_rows,
            'imported_rows': imported_rows,
            'file_paths': file_paths,
        })
    except Exception as e:  # noqa: BLE001
        logger.error(f"OHLC backfill failed: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@bp_ohlc.post("/backfill/preset")
def ohlc_backfill_preset():
    try:
        data = request.get_json(force=True) or {}
        preset = str(data.get('preset', '')).strip()
        mapping = {
            'last_1h_1m': {"hours_from_end": 1, "res": '1m'},
            'last_24h_1h': {"hours_from_end": 24, "res": '1h'},
            'last_7d_4h': {"hours_from_end": 7*24, "res": '4h'},
            'last_30d_1d': {"hours_from_end": 30*24, "res": '1d'},
        }
        if preset not in mapping:
            return jsonify({"success": False, "error": f"Unknown preset '{preset}'"}), 400
        fwd = {
            'hours_from_end': mapping[preset]['hours_from_end'],
            'res': mapping[preset]['res'],
            'merge_to_db': True,
            'snapshot': True,
        }
        if isinstance(data.get('netuids'), list):
            fwd['netuids'] = data['netuids']
        # Call the same endpoint implementation directly
        with current_app.test_request_context('/api/services/ohlc/backfill', method='POST', json=fwd):
            return ohlc_backfill()
    except Exception as e:  # noqa: BLE001
        logger.error(f"OHLC backfill preset failed: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@bp_ohlc.get("/backfill/presets")
def ohlc_backfill_presets():
    try:
        presets = {
            'last_1h_1m': {"hours_from_end": 1, "res": '1m', "description": "Last 1 hour at 1-minute resolution"},
            'last_24h_1h': {"hours_from_end": 24, "res": '1h', "description": "Last 24 hours at 1-hour resolution"},
            'last_7d_4h': {"hours_from_end": 7*24, "res": '4h', "description": "Last 7 days at 4-hour resolution"},
            'last_30d_1d': {"hours_from_end": 30*24, "res": '1d', "description": "Last 30 days at 1-day resolution"},
        }
        return jsonify({"success": True, "presets": presets, "count": len(presets)})
    except Exception as e:  # noqa: BLE001
        logger.error(f"OHLC backfill presets failed: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@bp_ohlc.post("/backfill/enhanced")
def enhanced_ohlc_backfill():
    """Enhanced multi-subnet OHLC backfill endpoint with flexible time ranges and resolutions."""
    try:
        s_multi, s_all, merge_db, enhanced_multi, enhanced_single = _import_tools_or_503()
        if not enhanced_multi:
            return jsonify({"success": False, "error": "Enhanced backfill tools not available"}), 503

        data = request.get_json(force=True) or {}
        
        # Parse parameters
        subnet_ids = data.get('subnet_ids', [])
        if isinstance(subnet_ids, str):
            subnet_ids = [int(x.strip()) for x in subnet_ids.split(',')]
        elif not isinstance(subnet_ids, list):
            return jsonify({"success": False, "error": "subnet_ids must be a list or comma-separated string"}), 400
            
        hours_back = int(data.get('hours_back', 12))
        resolution = str(data.get('resolution', '15m'))
        end_unix = data.get('end_unix')  # Optional, defaults to current time
        individual_files = bool(data.get('individual_files', True))
        combined_file = data.get('combined_file')  # Optional
        create_csv = bool(data.get('create_csv', True))  # Default to True for backward compatibility
        merge_to_db = bool(data.get('merge_to_db', False))
        
        # Validate resolution
        valid_resolutions = ['1m', '5m', '15m', '30m', '1h', '4h', '1d']
        if resolution not in valid_resolutions:
            return jsonify({
                "success": False, 
                "error": f"Invalid resolution '{resolution}'. Must be one of: {valid_resolutions}"
            }), 400
        
        # Validate subnet IDs
        if not subnet_ids:
            return jsonify({"success": False, "error": "At least one subnet_id is required"}), 400
            
        logger.info(f"Enhanced OHLC backfill request: subnets={subnet_ids}, hours_back={hours_back}, resolution={resolution}")
        
        # Call enhanced backfill function
        result = enhanced_multi(
            subnet_ids=subnet_ids,
            hours_back=hours_back,
            resolution=resolution,
            end_unix=end_unix,
            individual_files=individual_files,
            combined_file=combined_file,
            create_csv=create_csv
        )
        
        if not result.get('success'):
            return jsonify({
                "success": False,
                "error": "Backfill failed",
                "details": result.get('errors', [])
            }), 500
        
        # Optional database merge
        imported_rows = 0
        if merge_to_db and result.get('files_created'):
            try:
                from tools.tools_database import merge_csv_files_to_database
                merge_result = merge_csv_files_to_database(
                    csv_files=result['files_created'],
                    db_path="data/market_data.db",
                    table_name="subnet_ohlc_minute",
                    merge_strategy="append"
                )
                if merge_result.get('success'):
                    imported_rows = merge_result.get('total_rows', 0)
                    logger.info(f"Successfully imported {imported_rows} rows to database")
                else:
                    logger.warning(f"Database merge failed: {merge_result.get('error')}")
            except Exception as e:
                logger.warning(f"Database merge error: {e}")
        
        # Prepare response
        response_data = {
            "success": True,
            "parameters": {
                "subnet_ids": subnet_ids,
                "hours_back": hours_back,
                "resolution": resolution,
                "end_unix": end_unix,
                "individual_files": individual_files,
                "combined_file": combined_file,
                "merge_to_db": merge_to_db
            },
            "results": {
                "total_rows": result.get('total_rows', 0),
                "files_created": len(result.get('files_created', [])),
                "file_paths": result.get('files_created', []),
                "subnet_results": result.get('subnet_results', {}),
                "imported_rows": imported_rows
            },
            "time_range": result.get('parameters', {})
        }
        
        if result.get('combined_file'):
            response_data['results']['combined_file'] = result['combined_file']
            
        return jsonify(response_data)
        
    except Exception as e:
        logger.error(f"Enhanced OHLC backfill failed: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@bp_ohlc.post("/backfill/time-range")
def time_range_ohlc_backfill():
    """Precise time range OHLC backfill for a single subnet."""
    try:
        s_multi, s_all, merge_db, enhanced_multi, enhanced_single = _import_tools_or_503()
        if not enhanced_single:
            return jsonify({"success": False, "error": "Time range backfill tools not available"}), 503

        data = request.get_json(force=True) or {}
        
        # Parse parameters
        netuid = data.get('netuid')
        start_unix = data.get('start_unix')
        end_unix = data.get('end_unix')
        resolution = str(data.get('resolution', '15m'))
        output_file = data.get('output_file')
        create_csv = bool(data.get('create_csv', True))  # Default to True for backward compatibility
        merge_to_db = bool(data.get('merge_to_db', False))
        
        # Validate required parameters
        if netuid is None:
            return jsonify({"success": False, "error": "netuid is required"}), 400
        if start_unix is None:
            return jsonify({"success": False, "error": "start_unix is required"}), 400
        if end_unix is None:
            return jsonify({"success": False, "error": "end_unix is required"}), 400
            
        try:
            netuid = int(netuid)
            start_unix = int(start_unix)
            end_unix = int(end_unix)
        except ValueError:
            return jsonify({"success": False, "error": "netuid, start_unix, and end_unix must be integers"}), 400
            
        if start_unix >= end_unix:
            return jsonify({"success": False, "error": "start_unix must be less than end_unix"}), 400
        
        logger.info(f"Time range OHLC backfill: subnet={netuid}, start={start_unix}, end={end_unix}, resolution={resolution}")
        
        # Call time range backfill function
        result = enhanced_single(
            netuid=netuid,
            start_unix=start_unix,
            end_unix=end_unix,
            resolution=resolution,
            output_file=output_file,
            create_csv=create_csv
        )
        
        if not result.get('success'):
            return jsonify({
                "success": False,
                "error": result.get('error', 'Time range backfill failed')
            }), 500
        
        # Optional database merge
        imported_rows = 0
        if merge_to_db and result.get('file_path'):
            try:
                from tools.tools_database import merge_csv_files_to_database
                merge_result = merge_csv_files_to_database(
                    csv_files=[result['file_path']],
                    db_path="data/market_data.db",
                    table_name="subnet_ohlc_minute",
                    merge_strategy="append"
                )
                if merge_result.get('success'):
                    imported_rows = merge_result.get('total_rows', 0)
                    logger.info(f"Successfully imported {imported_rows} rows to database")
                else:
                    logger.warning(f"Database merge failed: {merge_result.get('error')}")
            except Exception as e:
                logger.warning(f"Database merge error: {e}")
        
        # Prepare response
        response_data = {
            "success": True,
            "parameters": {
                "netuid": netuid,
                "start_unix": start_unix,
                "end_unix": end_unix,
                "resolution": resolution,
                "output_file": output_file,
                "merge_to_db": merge_to_db
            },
            "results": {
                "rows": result.get('rows', 0),
                "file_path": result.get('file_path'),
                "imported_rows": imported_rows,
                "time_range": result.get('time_range', {})
            }
        }
            
        return jsonify(response_data)
        
    except Exception as e:
        logger.error(f"Time range OHLC backfill failed: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

