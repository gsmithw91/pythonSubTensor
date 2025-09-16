#!/usr/bin/env python3
"""
Service Configuration Management Routes

Provides advanced configuration management for all Bittensor services including
environment variables, database-backed configs, validation, and hot-reloading.
"""

import os
import json
import yaml
from datetime import datetime
from typing import Dict, Any, List, Optional
from flask import Blueprint, jsonify, request
import importlib

from config.logging_config import get_logger
from services.service_registry import get_service_registry, ServiceInfo
from services.core.generic_db_service import get_generic_db_service
from server.service_hub import get_service

bp_service_config = Blueprint("service_config", __name__, url_prefix="/api/services/config")
logger = get_logger("service_config", extra={"service": "service_config"})

class ServiceConfigManager:
    """Advanced service configuration management"""
    
    @staticmethod
    def get_service_config(service_name: str, source: str = "auto") -> Dict[str, Any]:
        """Get service configuration from various sources"""
        registry = get_service_registry()
        service_info = registry.get_service(service_name)
        
        if not service_info:
            raise ValueError(f"Service '{service_name}' not found")
        
        config_data = {
            "service_name": service_name,
            "source": source,
            "config": {},
            "metadata": {
                "config_keys": service_info.config_keys,
                "last_updated": None,
                "validation_errors": []
            }
        }
        
        if source == "auto":
            # Try database first, then instance, then environment
            for src in ["database", "instance", "environment"]:
                try:
                    config = ServiceConfigManager._get_config_from_source(service_name, service_info, src)
                    if config:
                        config_data["config"] = config
                        config_data["source"] = src
                        break
                except Exception:
                    continue
        else:
            config_data["config"] = ServiceConfigManager._get_config_from_source(
                service_name, service_info, source
            )
        
        # Validate configuration
        validation_errors = ServiceConfigManager._validate_config(service_info, config_data["config"])
        config_data["metadata"]["validation_errors"] = validation_errors
        
        return config_data
    
    @staticmethod
    def _get_config_from_source(service_name: str, service_info: ServiceInfo, source: str) -> Dict[str, Any]:
        """Get configuration from specific source"""
        if source == "database":
            return ServiceConfigManager._get_database_config(service_name)
        elif source == "instance":
            return ServiceConfigManager._get_instance_config(service_name)
        elif source == "environment":
            return ServiceConfigManager._get_environment_config(service_info)
        else:
            raise ValueError(f"Unknown config source: {source}")
    
    @staticmethod
    def _get_database_config(service_name: str) -> Dict[str, Any]:
        """Get configuration from database"""
        try:
            gdb = get_generic_db_service()
            
            # Ensure table exists
            gdb.create_table(
                table="service_configs",
                schema={
                    "service_name": "TEXT PRIMARY KEY",
                    "config": "TEXT",
                    "updated_at": "TEXT",
                    "updated_by": "TEXT",
                    "version": "INTEGER DEFAULT 1"
                },
                primary_key=["service_name"],
                if_not_exists=True,
            )
            
            result = gdb.query(
                sql="SELECT config, updated_at, updated_by, version FROM service_configs WHERE service_name = ? LIMIT 1",
                params=[service_name],
                limit=1,
            )
            
            rows = (result or {}).get("rows") or []
            if rows:
                row = rows[0]
                config = json.loads(row.get("config") or "{}")
                config["_metadata"] = {
                    "updated_at": row.get("updated_at"),
                    "updated_by": row.get("updated_by"),
                    "version": row.get("version", 1)
                }
                return config
            
            return {}
            
        except Exception as e:
            logger.warning(f"Failed to get database config for {service_name}: {e}")
            return {}
    
    @staticmethod
    def _get_instance_config(service_name: str) -> Dict[str, Any]:
        """Get configuration from service instance"""
        try:
            instance = get_service(service_name)
            if instance and hasattr(instance, 'get_config') and callable(getattr(instance, 'get_config')):
                return instance.get_config() or {}
            return {}
        except Exception as e:
            logger.warning(f"Failed to get instance config for {service_name}: {e}")
            return {}
    
    @staticmethod
    def _get_environment_config(service_info: ServiceInfo) -> Dict[str, Any]:
        """Get configuration from environment variables"""
        config = {}
        for key in service_info.config_keys:
            value = os.getenv(key)
            if value is not None:
                # Try to parse as JSON/boolean/number
                config[key] = ServiceConfigManager._parse_env_value(value)
            else:
                config[key] = None
        return config
    
    @staticmethod
    def _parse_env_value(value: str) -> Any:
        """Parse environment variable value to appropriate type"""
        if not value:
            return value
        
        # Try boolean
        if value.lower() in ("true", "false"):
            return value.lower() == "true"
        
        # Try integer
        try:
            return int(value)
        except ValueError:
            pass
        
        # Try float
        try:
            return float(value)
        except ValueError:
            pass
        
        # Try JSON
        try:
            return json.loads(value)
        except (json.JSONDecodeError, ValueError):
            pass
        
        # Return as string
        return value
    
    @staticmethod
    def _validate_config(service_info: ServiceInfo, config: Dict[str, Any]) -> List[str]:
        """Validate service configuration"""
        errors = []
        
        # Check required keys
        for key in service_info.config_keys:
            if key not in config or config[key] is None:
                errors.append(f"Missing required configuration key: {key}")
        
        # Service-specific validation
        errors.extend(ServiceConfigManager._validate_service_specific(service_info.name, config))
        
        return errors
    
    @staticmethod
    def _validate_service_specific(service_name: str, config: Dict[str, Any]) -> List[str]:
        """Service-specific configuration validation"""
        errors = []
        
        # Discord service validation
        if "discord" in service_name.lower():
            if "DISCORD_TOKEN" in config and config["DISCORD_TOKEN"]:
                token = str(config["DISCORD_TOKEN"])
                if not token.startswith(("Bot ", "Bearer ")):
                    errors.append("DISCORD_TOKEN should start with 'Bot ' or 'Bearer '")
        
        # Database service validation
        if "db" in service_name.lower():
            if "DB_PATH" in config or "GENERIC_DB_PATH" in config:
                db_path = config.get("DB_PATH") or config.get("GENERIC_DB_PATH")
                if db_path and not os.path.exists(os.path.dirname(str(db_path))):
                    errors.append(f"Database directory does not exist: {os.path.dirname(str(db_path))}")
        
        # Alert service validation
        if "alert" in service_name.lower():
            interval_keys = [k for k in config.keys() if "INTERVAL" in k]
            for key in interval_keys:
                try:
                    interval = int(config[key])
                    if interval < 10:
                        errors.append(f"{key} should be at least 10 seconds")
                except (ValueError, TypeError):
                    errors.append(f"{key} should be a valid integer")
        
        return errors
    
    @staticmethod
    def update_service_config(service_name: str, config_updates: Dict[str, Any], 
                            target: str = "database", updated_by: str = "api") -> Dict[str, Any]:
        """Update service configuration"""
        registry = get_service_registry()
        service_info = registry.get_service(service_name)
        
        if not service_info:
            raise ValueError(f"Service '{service_name}' not found")
        
        # Get current config
        current_config = ServiceConfigManager.get_service_config(service_name, target)["config"]
        
        # Merge updates
        updated_config = {**current_config, **config_updates}
        
        # Remove metadata if present
        if "_metadata" in updated_config:
            del updated_config["_metadata"]
        
        # Validate updated config
        validation_errors = ServiceConfigManager._validate_config(service_info, updated_config)
        if validation_errors:
            raise ValueError(f"Configuration validation failed: {', '.join(validation_errors)}")
        
        # Save to target
        if target == "database":
            ServiceConfigManager._save_database_config(service_name, updated_config, updated_by)
        elif target == "instance":
            ServiceConfigManager._save_instance_config(service_name, updated_config)
        elif target == "environment":
            ServiceConfigManager._save_environment_config(service_info, updated_config)
        else:
            raise ValueError(f"Unknown config target: {target}")
        
        # Try to reload service configuration
        ServiceConfigManager._reload_service_config(service_name)
        
        return {
            "service_name": service_name,
            "target": target,
            "updated_keys": list(config_updates.keys()),
            "updated_at": datetime.utcnow().isoformat(),
            "updated_by": updated_by
        }
    
    @staticmethod
    def _save_database_config(service_name: str, config: Dict[str, Any], updated_by: str):
        """Save configuration to database"""
        gdb = get_generic_db_service()
        
        # Get current version
        current_version = 1
        try:
            result = gdb.query(
                sql="SELECT version FROM service_configs WHERE service_name = ? LIMIT 1",
                params=[service_name],
                limit=1,
            )
            rows = (result or {}).get("rows") or []
            if rows:
                current_version = (rows[0].get("version") or 0) + 1
        except Exception:
            pass
        
        # Save new config
        row = {
            "service_name": service_name,
            "config": json.dumps(config),
            "updated_at": datetime.utcnow().isoformat(timespec="seconds") + "Z",
            "updated_by": updated_by,
            "version": current_version
        }
        
        gdb.upsert_rows("service_configs", [row], key_columns=["service_name"])
    
    @staticmethod
    def _save_instance_config(service_name: str, config: Dict[str, Any]):
        """Save configuration to service instance"""
        instance = get_service(service_name)
        if instance and hasattr(instance, 'update_config') and callable(getattr(instance, 'update_config')):
            instance.update_config(config)
        else:
            raise ValueError(f"Service {service_name} does not support instance config updates")
    
    @staticmethod
    def _save_environment_config(service_info: ServiceInfo, config: Dict[str, Any]):
        """Save configuration to environment variables"""
        for key in service_info.config_keys:
            if key in config:
                value = config[key]
                if value is not None:
                    os.environ[key] = str(value)
                elif key in os.environ:
                    del os.environ[key]
    
    @staticmethod
    def _reload_service_config(service_name: str):
        """Attempt to reload service configuration"""
        try:
            instance = get_service(service_name)
            if instance and hasattr(instance, 'reload_config') and callable(getattr(instance, 'reload_config')):
                instance.reload_config()
        except Exception as e:
            logger.warning(f"Failed to reload config for {service_name}: {e}")

# API Routes

@bp_service_config.route("/<service_name>", methods=["GET"])
def get_service_config(service_name: str):
    """Get service configuration"""
    try:
        source = request.args.get("source", "auto")
        format_type = request.args.get("format", "json")
        
        config_data = ServiceConfigManager.get_service_config(service_name, source)
        
        if format_type.lower() == "yaml":
            yaml_content = yaml.safe_dump(config_data["config"], sort_keys=False)
            return bp_service_config.response_class(
                response=yaml_content,
                status=200,
                mimetype="text/yaml",
            )
        
        return jsonify({"success": True, **config_data})
        
    except ValueError as e:
        return jsonify({"success": False, "error": str(e)}), 404
    except Exception as e:
        logger.error(f"Failed to get config for {service_name}: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

@bp_service_config.route("/<service_name>", methods=["POST", "PUT"])
def update_service_config(service_name: str):
    """Update service configuration"""
    try:
        data = request.get_json(force=True) or {}
        
        # Support YAML input
        if "yaml" in data and isinstance(data["yaml"], str):
            try:
                config_updates = yaml.safe_load(data["yaml"]) or {}
            except Exception as e:
                return jsonify({"success": False, "error": f"Invalid YAML: {e}"}), 400
        else:
            config_updates = data.get("config", data)
        
        target = data.get("target", "database")
        updated_by = data.get("updated_by", "api")
        
        result = ServiceConfigManager.update_service_config(
            service_name, config_updates, target, updated_by
        )
        
        return jsonify({"success": True, **result})
        
    except ValueError as e:
        return jsonify({"success": False, "error": str(e)}), 400
    except Exception as e:
        logger.error(f"Failed to update config for {service_name}: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

@bp_service_config.route("/<service_name>/validate", methods=["POST"])
def validate_service_config(service_name: str):
    """Validate service configuration without saving"""
    try:
        data = request.get_json(force=True) or {}
        config_to_validate = data.get("config", {})
        
        registry = get_service_registry()
        service_info = registry.get_service(service_name)
        
        if not service_info:
            return jsonify({"success": False, "error": f"Service '{service_name}' not found"}), 404
        
        validation_errors = ServiceConfigManager._validate_config(service_info, config_to_validate)
        
        return jsonify({
            "success": True,
            "valid": len(validation_errors) == 0,
            "errors": validation_errors,
            "service_name": service_name
        })
        
    except Exception as e:
        logger.error(f"Failed to validate config for {service_name}: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

@bp_service_config.route("/<service_name>/history", methods=["GET"])
def get_config_history(service_name: str):
    """Get configuration change history"""
    try:
        gdb = get_generic_db_service()
        
        # Create history table if it doesn't exist
        gdb.create_table(
            table="service_config_history",
            schema={
                "id": "INTEGER PRIMARY KEY AUTOINCREMENT",
                "service_name": "TEXT",
                "config": "TEXT",
                "updated_at": "TEXT",
                "updated_by": "TEXT",
                "version": "INTEGER",
                "change_summary": "TEXT"
            },
            if_not_exists=True,
        )
        
        limit = min(int(request.args.get("limit", 10)), 100)
        
        result = gdb.query(
            sql="""SELECT config, updated_at, updated_by, version, change_summary 
                   FROM service_config_history 
                   WHERE service_name = ? 
                   ORDER BY version DESC 
                   LIMIT ?""",
            params=[service_name, limit],
        )
        
        rows = (result or {}).get("rows") or []
        history = []
        
        for row in rows:
            history.append({
                "config": json.loads(row.get("config") or "{}"),
                "updated_at": row.get("updated_at"),
                "updated_by": row.get("updated_by"),
                "version": row.get("version"),
                "change_summary": row.get("change_summary")
            })
        
        return jsonify({
            "success": True,
            "service_name": service_name,
            "history": history,
            "total_versions": len(history)
        })
        
    except Exception as e:
        logger.error(f"Failed to get config history for {service_name}: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

@bp_service_config.route("/<service_name>/reload", methods=["POST"])
def reload_service_config(service_name: str):
    """Reload service configuration"""
    try:
        ServiceConfigManager._reload_service_config(service_name)
        
        return jsonify({
            "success": True,
            "message": f"Configuration reloaded for {service_name}",
            "reloaded_at": datetime.utcnow().isoformat()
        })
        
    except Exception as e:
        logger.error(f"Failed to reload config for {service_name}: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

@bp_service_config.route("/bulk-update", methods=["POST"])
def bulk_update_configs():
    """Update multiple service configurations at once"""
    try:
        data = request.get_json(force=True) or {}
        services_config = data.get("services", {})
        target = data.get("target", "database")
        updated_by = data.get("updated_by", "api")
        
        results = {}
        
        for service_name, config_updates in services_config.items():
            try:
                result = ServiceConfigManager.update_service_config(
                    service_name, config_updates, target, updated_by
                )
                results[service_name] = {"success": True, **result}
            except Exception as e:
                results[service_name] = {"success": False, "error": str(e)}
        
        successful = sum(1 for r in results.values() if r.get("success", False))
        total = len(results)
        
        return jsonify({
            "success": True,
            "summary": {
                "total": total,
                "successful": successful,
                "failed": total - successful
            },
            "results": results
        })
        
    except Exception as e:
        logger.error(f"Bulk config update failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500
