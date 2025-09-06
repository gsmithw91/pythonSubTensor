"""
Database Management Tools

LangChain tools for comprehensive database operations including CSV import/export,
schema management, data analysis, and integration with the trading system agents.

These tools provide a unified interface for managing all databases in the system:
- API rate manager database
- Alert system database  
- Market data database
- Analysis results database
- Portfolio tracking database
"""

import sqlite3
import pandas as pd
import json
import os
import logging
import shutil
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, Union, Tuple
from pathlib import Path
from langchain_core.tools import tool as _lc_tool

from logs.logger import setup_logger

# Create a simple log wrapper since logging_config doesn't exist
def log_tool_wrapper(tool_name):
    def decorator(func):
        # Preserve function metadata for LangChain
        wrapper = func
        wrapper.__name__ = func.__name__
        wrapper.__doc__ = func.__doc__
        return wrapper
    return decorator

logger = logging.getLogger(__name__)

def _sanitize_identifier(name: str) -> str:
    """Sanitize SQL identifiers (table/view/index names) to prevent injection.

    Allows only letters, numbers, and underscores. Replaces invalid chars with '_'.
    Ensures it doesn't start with a digit. Falls back to 'obj' if empty.
    """
    import re
    if not isinstance(name, str):
        return "obj"
    safe = re.sub(r"[^A-Za-z0-9_]", "_", name)
    if not safe:
        return "obj"
    if safe[0].isdigit():
        safe = f"_{safe}"
    safe = re.sub(r"_+", "_", safe)
    return safe[:64]


@_lc_tool
@log_tool_wrapper("create_database_table")
def create_database_table(
    db_path: str,
    table_name: str,
    schema: Dict[str, str],
    description: Optional[str] = None,
    drop_if_exists: bool = False
) -> Dict[str, Any]:
    """
    Create a new database table with specified schema.
    
    Args:
        db_path: Path to the database file
        table_name: Name of the table to create
        schema: Dictionary mapping column names to SQL types
        description: Optional description of the table
        drop_if_exists: Whether to drop existing table first
    
    Returns:
        Dict with success status and table creation details
    """
    try:
        # Ensure database directory exists
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        
        with sqlite3.connect(db_path) as conn:
            cursor = conn.cursor()
            
            # Drop table if requested
            safe_table = _sanitize_identifier(table_name)
            if drop_if_exists:
                cursor.execute(f"DROP TABLE IF EXISTS {safe_table}")
            
            # Build CREATE TABLE statement
            columns = []
            for col_name, col_type in schema.items():
                columns.append(f"{col_name} {col_type}")
            
            create_sql = f"CREATE TABLE IF NOT EXISTS {safe_table} ({', '.join(columns)})"
            cursor.execute(create_sql)
            
            # Add table description as comment if provided
            if description:
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS table_metadata (
                        table_name TEXT PRIMARY KEY,
                        description TEXT,
                        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                    )
                """)
                cursor.execute("""
                    INSERT OR REPLACE INTO table_metadata (table_name, description)
                    VALUES (?, ?)
                """, (safe_table, description))
            
            conn.commit()
        
        logger.info(f"Created table {safe_table} in {db_path}")
        
        return {
            "success": True,
            "table_name": safe_table,
            "database": db_path,
            "columns": list(schema.keys()),
            "schema": schema,
            "description": description,
            "message": f"Successfully created table '{safe_table}' with {len(schema)} columns"
        }
        
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "message": f"Failed to create table '{table_name}': {str(e)}"
        }


@_lc_tool
@log_tool_wrapper("insert_csv_to_database")
def insert_csv_to_database(
    csv_file_path: str,
    db_path: str,
    table_name: str,
    create_table: bool = True,
    column_mapping: Optional[Dict[str, str]] = None,
    batch_size: int = 1000
) -> Dict[str, Any]:
    """
    Import CSV data into a database table.
    
    Args:
        csv_file_path: Path to the CSV file
        db_path: Path to the database file
        table_name: Name of the target table
        create_table: Whether to create table if it doesn't exist
        column_mapping: Optional mapping of CSV columns to database columns
        batch_size: Number of rows to insert per batch
    
    Returns:
        Dict with success status and import details
    """
    try:
        # Read CSV file
        df = pd.read_csv(csv_file_path)
        
        if df.empty:
            return {
                "success": False,
                "error": "CSV file is empty",
                "message": f"No data found in {csv_file_path}"
            }
        
        # Apply column mapping if provided
        if column_mapping:
            df = df.rename(columns=column_mapping)
        
        # Clean column names (remove spaces, special characters)
        df.columns = [col.replace(' ', '_').replace('-', '_').replace('.', '_') 
                     for col in df.columns]
        
        # Ensure database directory exists
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        
        with sqlite3.connect(db_path) as conn:
            # Create table if requested
            if create_table:
                # Infer schema from DataFrame
                schema = {}
                for col in df.columns:
                    dtype = df[col].dtype
                    if pd.api.types.is_integer_dtype(dtype):
                        schema[col] = "INTEGER"
                    elif pd.api.types.is_float_dtype(dtype):
                        schema[col] = "REAL"
                    elif pd.api.types.is_datetime64_any_dtype(dtype):
                        schema[col] = "DATETIME"
                    else:
                        schema[col] = "TEXT"
                
                # Add metadata columns
                schema["import_timestamp"] = "DATETIME DEFAULT CURRENT_TIMESTAMP"
                schema["source_file"] = "TEXT"
                
                # Create table
                columns = []
                for col_name, col_type in schema.items():
                    columns.append(f"{col_name} {col_type}")
                
                create_sql = f"CREATE TABLE IF NOT EXISTS {table_name} ({', '.join(columns)})"
                conn.execute(create_sql)
            
            # Add metadata columns to DataFrame
            df["source_file"] = os.path.basename(csv_file_path)
            
            # Insert data in batches
            total_rows = len(df)
            inserted_rows = 0
            
            for i in range(0, total_rows, batch_size):
                batch = df.iloc[i:i + batch_size]
                batch.to_sql(table_name, conn, if_exists='append', index=False)
                inserted_rows += len(batch)
                
                if total_rows > batch_size:
                    logger.info(f"Inserted {inserted_rows}/{total_rows} rows into {table_name}")
        
        logger.info(f"Successfully imported {total_rows} rows from {csv_file_path} to {table_name}")
        
        return {
            "success": True,
            "table_name": table_name,
            "database": db_path,
            "source_file": csv_file_path,
            "rows_imported": total_rows,
            "columns": list(df.columns),
            "message": f"Successfully imported {total_rows} rows from {os.path.basename(csv_file_path)} to table '{table_name}'"
        }
        
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "message": f"Failed to import CSV to database: {str(e)}"
        }


@_lc_tool
@log_tool_wrapper("export_table_to_csv")
def export_table_to_csv(
    db_path: str,
    table_name: str,
    output_path: str,
    where_clause: Optional[str] = None,
    columns: Optional[List[str]] = None,
    limit: Optional[int] = None
) -> Dict[str, Any]:
    """
    Export database table data to CSV file.
    
    Args:
        db_path: Path to the database file
        table_name: Name of the table to export
        output_path: Path for the output CSV file
        where_clause: Optional SQL WHERE clause for filtering
        columns: Optional list of columns to export
        limit: Optional limit on number of rows
    
    Returns:
        Dict with success status and export details
    """
    try:
        # Ensure output directory exists
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        
        with sqlite3.connect(db_path) as conn:
            # Build query
            if columns:
                column_str = ", ".join(columns)
            else:
                column_str = "*"
            safe_table = _sanitize_identifier(table_name)
            query = f"SELECT {column_str} FROM {safe_table}"
            
            if where_clause:
                query += f" WHERE {where_clause}"
            
            if limit:
                query += f" LIMIT {limit}"
            
            # Execute query and export to CSV
            df = pd.read_sql_query(query, conn)
            
            if df.empty:
                return {
                    "success": False,
                    "error": "No data found",
                    "message": f"No rows match the criteria in table '{table_name}'"
                }
            
            df.to_csv(output_path, index=False)
        
        logger.info(f"Exported {len(df)} rows from {safe_table} to {output_path}")
        
        payload = {
            "success": True,
            "table_name": safe_table,
            "database": db_path,
            "output_file": output_path,
            "rows_exported": len(df),
            "columns": list(df.columns),
            "query": query,
            "message": f"Successfully exported {len(df)} rows from '{safe_table}' to {os.path.basename(output_path)}"
        }
        try:
            from tools.response_formatter import ResponseFormatter
            payload["frontend"] = ResponseFormatter.frontend_payload(
                output_type="db_export",
                data={"table": safe_table, "file": output_path, "rows": len(df)},
                message=payload["message"]
            )
        except Exception:
            pass
        return payload
        
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "message": f"Failed to export table to CSV: {str(e)}"
        }


@_lc_tool
@log_tool_wrapper("query_database")
def query_database(
    db_path: str,
    query: str,
    parameters: Optional[List[Any]] = None,
    format_output: bool = True,
    limit: int = 100
) -> Dict[str, Any]:
    """
    Execute a SQL query against the database.
    
    Args:
        db_path: Path to the database file
        query: SQL query to execute
        parameters: Optional parameters for parameterized queries
        format_output: Whether to format output for display
        limit: Maximum number of rows to return
    
    Returns:
        Dict with query results and execution details
    """
    try:
        with sqlite3.connect(db_path) as conn:
            # Add LIMIT if not present in query and it's a SELECT
            if query.strip().upper().startswith('SELECT') and 'LIMIT' not in query.upper():
                query += f" LIMIT {limit}"
            
            # Execute query
            if parameters:
                cursor = conn.execute(query, parameters)
            else:
                cursor = conn.execute(query)
            
            # Get results
            if query.strip().upper().startswith('SELECT'):
                columns = [description[0] for description in cursor.description]
                rows = cursor.fetchall()
                
                # Format results
                results = []
                for row in rows:
                    results.append(dict(zip(columns, row)))
                
                return {
                    "success": True,
                    "database": db_path,
                    "query": query,
                    "columns": columns,
                    "results": results,
                    "row_count": len(results),
                    "message": f"Query executed successfully, returned {len(results)} rows"
                }
            else:
                # For non-SELECT queries
                affected_rows = cursor.rowcount
                return {
                    "success": True,
                    "database": db_path,
                    "query": query,
                    "affected_rows": affected_rows,
                    "message": f"Query executed successfully, affected {affected_rows} rows"
                }
        
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "query": query,
            "message": f"Failed to execute query: {str(e)}"
        }


@_lc_tool
@log_tool_wrapper("describe_database_schema")
def describe_database_schema(
    db_path: str,
    table_name: Optional[str] = None
) -> Dict[str, Any]:
    """
    Describe database schema for a specific table or entire database.
    
    Args:
        db_path: Path to the database file
        table_name: Optional specific table name to describe
    
    Returns:
        Dict with schema information
    """
    try:
        with sqlite3.connect(db_path) as conn:
            cursor = conn.cursor()
            
            if table_name:
                # Describe specific table
                safe_table = _sanitize_identifier(table_name)
                cursor.execute(f"PRAGMA table_info({safe_table})")
                columns = cursor.fetchall()
                
                if not columns:
                    return {
                        "success": False,
                        "error": "Table not found",
                        "message": f"Table '{table_name}' does not exist in database"
                    }
                
                schema_info = {
                    "table_name": table_name,
                    "columns": []
                }
                
                for col in columns:
                    schema_info["columns"].append({
                        "name": col[1],
                        "type": col[2],
                        "not_null": bool(col[3]),
                        "default_value": col[4],
                        "primary_key": bool(col[5])
                    })
                
                # Get row count
                cursor.execute(f"SELECT COUNT(*) FROM {safe_table}")
                row_count = cursor.fetchone()[0]
                schema_info["row_count"] = row_count
                
                payload = {
                    "success": True,
                    "database": db_path,
                    "schema": schema_info,
                    "message": f"Schema for table '{safe_table}': {len(schema_info['columns'])} columns, {row_count} rows"
                }
                try:
                    from tools.response_formatter import ResponseFormatter
                    payload["frontend"] = ResponseFormatter.frontend_payload(
                        output_type="db_schema",
                        data=schema_info,
                        message=payload["message"]
                    )
                except Exception:
                    pass
                return payload
            else:
                # Describe entire database
                cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
                tables = cursor.fetchall()
                
                database_schema = {
                    "database_path": db_path,
                    "tables": []
                }
                
                for table in tables:
                    table_name = table[0]
                    cursor.execute(f"PRAGMA table_info({table_name})")
                    columns = cursor.fetchall()
                    
                    cursor.execute(f"SELECT COUNT(*) FROM {table_name}")
                    row_count = cursor.fetchone()[0]
                    
                    table_info = {
                        "name": table_name,
                        "row_count": row_count,
                        "columns": [{"name": col[1], "type": col[2]} for col in columns]
                    }
                    database_schema["tables"].append(table_info)
                
                payload = {
                    "success": True,
                    "database": db_path,
                    "schema": database_schema,
                    "message": f"Database schema: {len(database_schema['tables'])} tables"
                }
                try:
                    from tools.response_formatter import ResponseFormatter
                    payload["frontend"] = ResponseFormatter.frontend_payload(
                        output_type="db_schema",
                        data=database_schema,
                        message=payload["message"]
                    )
                except Exception:
                    pass
                return payload
        
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "message": f"Failed to describe database schema: {str(e)}"
        }


@_lc_tool
@log_tool_wrapper("list_database_tables")
def list_database_tables(db_path: str) -> Dict[str, Any]:
    """
    List all tables in a database with basic information.
    
    Args:
        db_path: Path to the database file
    
    Returns:
        Dict with list of tables and their information
    """
    try:
        if not os.path.exists(db_path):
            return {
                "success": False,
                "error": "Database not found",
                "message": f"Database file {db_path} does not exist"
            }
        
        with sqlite3.connect(db_path) as conn:
            cursor = conn.cursor()
            
            # Get all tables
            cursor.execute("""
                SELECT name, sql FROM sqlite_master 
                WHERE type='table' AND name NOT LIKE 'sqlite_%'
                ORDER BY name
            """)
            tables = cursor.fetchall()
            
            table_info = []
            for table_name, create_sql in tables:
                # Get row count
                cursor.execute(f"SELECT COUNT(*) FROM {table_name}")
                row_count = cursor.fetchone()[0]
                
                # Get column count
                cursor.execute(f"PRAGMA table_info({table_name})")
                columns = cursor.fetchall()
                
                table_info.append({
                    "name": table_name,
                    "row_count": row_count,
                    "column_count": len(columns),
                    "columns": [col[1] for col in columns]
                })
            
            payload = {
                "success": True,
                "database": db_path,
                "tables": table_info,
                "total_tables": len(table_info),
                "message": f"Found {len(table_info)} tables in database"
            }
            try:
                from tools.response_formatter import ResponseFormatter
                payload["frontend"] = ResponseFormatter.frontend_payload(
                    output_type="db_tables",
                    data={"tables": table_info},
                    message=payload["message"]
                )
            except Exception:
                pass
            return payload
        
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "message": f"Failed to list database tables: {str(e)}"
        }


@_lc_tool
@log_tool_wrapper("create_database_index")
def create_database_index(
    db_path: str,
    table_name: str,
    columns: List[str],
    index_name: Optional[str] = None,
    unique: bool = False
) -> Dict[str, Any]:
    """
    Create an index on database table columns for performance optimization.
    
    Args:
        db_path: Path to the database file
        table_name: Name of the table
        columns: List of column names for the index
        index_name: Optional custom index name
        unique: Whether to create a unique index
    
    Returns:
        Dict with success status and index creation details
    """
    try:
        if not index_name:
            index_name = f"idx_{table_name}_{'_'.join(columns)}"
        safe_table = _sanitize_identifier(table_name)
        safe_index = _sanitize_identifier(index_name)
        
        with sqlite3.connect(db_path) as conn:
            cursor = conn.cursor()
            
            # Check if table exists
            cursor.execute("""
                SELECT name FROM sqlite_master 
                WHERE type='table' AND name=?
            """, (safe_table,))
            
            if not cursor.fetchone():
                return {
                    "success": False,
                    "error": "Table not found",
                    "message": f"Table '{safe_table}' does not exist"
                }
            
            # Create index
            unique_clause = "UNIQUE " if unique else ""
            # Quote column names minimally by replacing invalid chars
            columns_str = ", ".join([c.replace('`', '').replace('"', '') for c in columns])
            
            create_index_sql = f"CREATE {unique_clause}INDEX IF NOT EXISTS {safe_index} ON {safe_table} ({columns_str})"
            cursor.execute(create_index_sql)
            
            conn.commit()
        
        logger.info(f"Created index {safe_index} on {safe_table}({columns_str})")
        
        return {
            "success": True,
            "database": db_path,
            "table_name": safe_table,
            "index_name": safe_index,
            "columns": columns,
            "unique": unique,
            "message": f"Successfully created {'unique ' if unique else ''}index '{index_name}' on columns {columns}"
        }
        
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "message": f"Failed to create index: {str(e)}"
        }


@_lc_tool
@log_tool_wrapper("backup_database")
def backup_database(
    db_path: str,
    backup_path: Optional[str] = None,
    compression: bool = True
) -> Dict[str, Any]:
    """
    Create a backup of the database.
    
    Args:
        db_path: Path to the database file
        backup_path: Optional custom backup path
        compression: Whether to compress the backup
    
    Returns:
        Dict with backup details
    """
    try:
        if not os.path.exists(db_path):
            return {
                "success": False,
                "error": "Database not found",
                "message": f"Database file {db_path} does not exist"
            }
        
        if not backup_path:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            db_name = os.path.splitext(os.path.basename(db_path))[0]
            backup_dir = os.path.join(os.path.dirname(db_path), "backups")
            os.makedirs(backup_dir, exist_ok=True)
            backup_path = os.path.join(backup_dir, f"{db_name}_backup_{timestamp}.db")
        
        # Create backup
        shutil.copy2(db_path, backup_path)
        
        # Compress if requested
        if compression:
            import gzip
            compressed_path = backup_path + ".gz"
            with open(backup_path, 'rb') as f_in:
                with gzip.open(compressed_path, 'wb') as f_out:
                    shutil.copyfileobj(f_in, f_out)
            os.remove(backup_path)
            backup_path = compressed_path
        
        backup_size = os.path.getsize(backup_path)
        
        logger.info(f"Created database backup: {backup_path}")
        
        return {
            "success": True,
            "source_database": db_path,
            "backup_path": backup_path,
            "backup_size_bytes": backup_size,
            "compressed": compression,
            "message": f"Successfully created {'compressed ' if compression else ''}backup at {backup_path}"
        }
        
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "message": f"Failed to create database backup: {str(e)}"
        }


@_lc_tool
@log_tool_wrapper("analyze_table_data")
def analyze_table_data(
    db_path: str,
    table_name: str,
    columns: Optional[List[str]] = None,
    analysis_type: str = "summary"
) -> Dict[str, Any]:
    """
    Perform statistical analysis on table data.
    
    Args:
        db_path: Path to the database file
        table_name: Name of the table to analyze
        columns: Optional list of columns to analyze
        analysis_type: Type of analysis - "summary", "distribution", "correlation"
    
    Returns:
        Dict with analysis results
    """
    try:
        with sqlite3.connect(db_path) as conn:
            # Load data into DataFrame
            if columns:
                column_str = ", ".join(columns)
                safe_table = _sanitize_identifier(table_name)
                query = f"SELECT {column_str} FROM {safe_table}"
            else:
                safe_table = _sanitize_identifier(table_name)
                query = f"SELECT * FROM {safe_table}"
            
            df = pd.read_sql_query(query, conn)
            
            if df.empty:
                return {
                    "success": False,
                    "error": "No data found",
                    "message": f"Table '{table_name}' is empty"
                }
            
            analysis_results = {
                "table_name": safe_table,
                "total_rows": len(df),
                "total_columns": len(df.columns),
                "analysis_type": analysis_type
            }
            
            if analysis_type == "summary":
                # Basic summary statistics
                numeric_columns = df.select_dtypes(include=['number']).columns
                
                if len(numeric_columns) > 0:
                    summary_stats = df[numeric_columns].describe().to_dict()
                    analysis_results["numeric_summary"] = summary_stats
                
                # Data types and null counts
                analysis_results["column_info"] = {}
                for col in df.columns:
                    analysis_results["column_info"][col] = {
                        "dtype": str(df[col].dtype),
                        "null_count": int(df[col].isnull().sum()),
                        "unique_count": int(df[col].nunique())
                    }
            
            elif analysis_type == "distribution":
                # Distribution analysis for numeric columns
                numeric_columns = df.select_dtypes(include=['number']).columns
                distributions = {}
                
                for col in numeric_columns:
                    distributions[col] = {
                        "min": float(df[col].min()),
                        "max": float(df[col].max()),
                        "mean": float(df[col].mean()),
                        "median": float(df[col].median()),
                        "std": float(df[col].std()),
                        "quartiles": {
                            "q25": float(df[col].quantile(0.25)),
                            "q75": float(df[col].quantile(0.75))
                        }
                    }
                
                analysis_results["distributions"] = distributions
            
            elif analysis_type == "correlation":
                # Correlation analysis
                numeric_columns = df.select_dtypes(include=['number']).columns
                
                if len(numeric_columns) > 1:
                    correlation_matrix = df[numeric_columns].corr().to_dict()
                    analysis_results["correlation_matrix"] = correlation_matrix
                else:
                    analysis_results["correlation_matrix"] = {}
                    analysis_results["note"] = "Not enough numeric columns for correlation analysis"
        
        payload = {
            "success": True,
            "database": db_path,
            "analysis": analysis_results,
            "message": f"Successfully analyzed table '{safe_table}' with {analysis_type} analysis"
        }
        try:
            from tools.response_formatter import ResponseFormatter
            payload["frontend"] = ResponseFormatter.frontend_payload(
                output_type="db_table_analysis",
                data=analysis_results,
                message=payload["message"]
            )
        except Exception:
            pass
        return payload
        
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "message": f"Failed to analyze table data: {str(e)}"
        }


@_lc_tool
@log_tool_wrapper("merge_csv_files_to_database")
def merge_csv_files_to_database(
    csv_files: List[str],
    db_path: str,
    table_name: str,
    merge_strategy: str = "append"
) -> Dict[str, Any]:
    """
    Merge multiple CSV files into a single database table.
    
    Args:
        csv_files: List of CSV file paths
        db_path: Path to the database file
        table_name: Name of the target table
        merge_strategy: How to merge - "append", "replace", "update"
    
    Returns:
        Dict with merge results
    """
    try:
        if not csv_files:
            return {
                "success": False,
                "error": "No CSV files provided",
                "message": "At least one CSV file must be specified"
            }
        
        # Read and combine all CSV files
        dataframes = []
        file_info = []
        
        for csv_file in csv_files:
            if not os.path.exists(csv_file):
                logger.warning(f"CSV file not found: {csv_file}")
                continue
            
            df = pd.read_csv(csv_file)
            if not df.empty:
                df["source_file"] = os.path.basename(csv_file)
                dataframes.append(df)
                file_info.append({
                    "file": csv_file,
                    "rows": len(df),
                    "columns": list(df.columns)
                })
        
        if not dataframes:
            return {
                "success": False,
                "error": "No valid CSV data found",
                "message": "None of the specified CSV files contained valid data"
            }
        
        # Combine all dataframes
        combined_df = pd.concat(dataframes, ignore_index=True, sort=False)
        
        # Clean column names
        combined_df.columns = [col.replace(' ', '_').replace('-', '_').replace('.', '_') 
                              for col in combined_df.columns]
        
        # Ensure database directory exists
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        
        # Write to database
        with sqlite3.connect(db_path) as conn:
            if merge_strategy == "replace":
                # Drop existing table
                safe_table = _sanitize_identifier(table_name)
                conn.execute(f"DROP TABLE IF EXISTS {safe_table}")
            
            # Insert data
            combined_df.to_sql(_sanitize_identifier(table_name), conn, if_exists='append', index=False)
        
        logger.info(f"Merged {len(csv_files)} CSV files into table {_sanitize_identifier(table_name)}")
        
        return {
            "success": True,
            "database": db_path,
            "table_name": _sanitize_identifier(table_name),
            "total_rows": len(combined_df),
            "total_columns": len(combined_df.columns),
            "source_files": file_info,
            "merge_strategy": merge_strategy,
            "message": f"Successfully merged {len(csv_files)} CSV files into table '{_sanitize_identifier(table_name)}' ({len(combined_df)} total rows)"
        }
        
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "message": f"Failed to merge CSV files to database: {str(e)}"
        }


@_lc_tool
@log_tool_wrapper("get_table_statistics")
def get_table_statistics(
    db_path: str,
    table_name: str,
    include_distributions: bool = False
) -> Dict[str, Any]:
    """
    Get comprehensive statistics for a database table.
    
    Args:
        db_path: Path to the database file
        table_name: Name of the table
        include_distributions: Whether to include distribution analysis
    
    Returns:
        Dict with table statistics
    """
    try:
        with sqlite3.connect(db_path) as conn:
            # Basic table info
            cursor = conn.cursor()
            safe_table = _sanitize_identifier(table_name)
            cursor.execute(f"SELECT COUNT(*) FROM {safe_table}")
            row_count = cursor.fetchone()[0]
            
            cursor.execute(f"PRAGMA table_info({safe_table})")
            columns_info = cursor.fetchall()
            
            # Load sample data for analysis
            df = pd.read_sql_query(f"SELECT * FROM {safe_table} LIMIT 10000", conn)
            
            statistics = {
                "table_name": table_name,
                "total_rows": row_count,
                "total_columns": len(columns_info),
                "sample_size": len(df),
                "columns": {}
            }
            
            # Analyze each column
            for col_info in columns_info:
                col_name = col_info[1]
                col_type = col_info[2]
                
                if col_name in df.columns:
                    col_stats = {
                        "sql_type": col_type,
                        "pandas_dtype": str(df[col_name].dtype),
                        "null_count": int(df[col_name].isnull().sum()),
                        "null_percentage": float(df[col_name].isnull().sum() / len(df) * 100),
                        "unique_count": int(df[col_name].nunique()),
                        "unique_percentage": float(df[col_name].nunique() / len(df) * 100)
                    }
                    
                    # Numeric column statistics
                    if pd.api.types.is_numeric_dtype(df[col_name]):
                        col_stats.update({
                            "min": float(df[col_name].min()) if not df[col_name].empty else None,
                            "max": float(df[col_name].max()) if not df[col_name].empty else None,
                            "mean": float(df[col_name].mean()) if not df[col_name].empty else None,
                            "median": float(df[col_name].median()) if not df[col_name].empty else None,
                            "std": float(df[col_name].std()) if not df[col_name].empty else None
                        })
                        
                        if include_distributions:
                            col_stats["quartiles"] = {
                                "q25": float(df[col_name].quantile(0.25)),
                                "q75": float(df[col_name].quantile(0.75))
                            }
                    
                    # Text column statistics
                    elif df[col_name].dtype == 'object':
                        col_stats.update({
                            "avg_length": float(df[col_name].astype(str).str.len().mean()),
                            "max_length": int(df[col_name].astype(str).str.len().max()),
                            "min_length": int(df[col_name].astype(str).str.len().min())
                        })
                        
                        if include_distributions:
                            # Most common values
                            value_counts = df[col_name].value_counts().head(5)
                            col_stats["top_values"] = value_counts.to_dict()
                    
                    statistics["columns"][col_name] = col_stats
            
            payload = {
                "success": True,
                "database": db_path,
                "statistics": statistics,
                "message": f"Generated statistics for table '{safe_table}' ({row_count} rows, {len(columns_info)} columns)"
            }
            try:
                from tools.response_formatter import ResponseFormatter
                payload["frontend"] = ResponseFormatter.frontend_payload(
                    output_type="db_table_stats",
                    data=statistics,
                    message=payload["message"]
                )
            except Exception:
                pass
            return payload
        
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "message": f"Failed to get table statistics: {str(e)}"
        }


@_lc_tool
@log_tool_wrapper("execute_custom_query")
def execute_custom_query(
    db_path: str,
    query: str,
    parameters: Optional[List[Any]] = None,
    return_format: str = "dict"
) -> Dict[str, Any]:
    """
    Execute a custom SQL query with advanced options.
    
    Args:
        db_path: Path to the database file
        query: SQL query to execute
        parameters: Optional parameters for parameterized queries
        return_format: Format for results - "dict", "list", "dataframe"
    
    Returns:
        Dict with query results in specified format
    """
    try:
        with sqlite3.connect(db_path) as conn:
            if return_format == "dataframe":
                df = pd.read_sql_query(query, conn, params=parameters)
                return {
                    "success": True,
                    "database": db_path,
                    "query": query,
                    "results": df.to_dict('records'),
                    "columns": list(df.columns),
                    "row_count": len(df),
                    "dataframe_info": {
                        "shape": df.shape,
                        "dtypes": df.dtypes.to_dict()
                    },
                    "message": f"Query executed successfully, returned {len(df)} rows as DataFrame"
                }
            else:
                cursor = conn.cursor()
                if parameters:
                    cursor.execute(query, parameters)
                else:
                    cursor.execute(query)
                
                if query.strip().upper().startswith('SELECT'):
                    columns = [description[0] for description in cursor.description]
                    rows = cursor.fetchall()
                    
                    if return_format == "dict":
                        results = [dict(zip(columns, row)) for row in rows]
                    else:  # list format
                        results = [list(row) for row in rows]
                    
                    payload = {
                        "success": True,
                        "database": db_path,
                        "query": query,
                        "columns": columns,
                        "results": results,
                        "row_count": len(results),
                        "return_format": return_format,
                        "message": f"Query executed successfully, returned {len(results)} rows"
                    }
                    try:
                        from tools.response_formatter import ResponseFormatter
                        payload["frontend"] = ResponseFormatter.frontend_payload(
                            output_type="db_query_results",
                            data={"columns": columns, "rows": results[:200]},
                            message=payload["message"]
                        )
                    except Exception:
                        pass
                    return payload
                else:
                    affected_rows = cursor.rowcount
                    return {
                        "success": True,
                        "database": db_path,
                        "query": query,
                        "affected_rows": affected_rows,
                        "message": f"Query executed successfully, affected {affected_rows} rows"
                    }
        
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "query": query,
            "message": f"Failed to execute custom query: {str(e)}"
        }


@_lc_tool
@log_tool_wrapper("optimize_database")
def optimize_database(
    db_path: str,
    vacuum: bool = True,
    analyze: bool = True,
    reindex: bool = False
) -> Dict[str, Any]:
    """
    Optimize database performance through maintenance operations.
    
    Args:
        db_path: Path to the database file
        vacuum: Whether to run VACUUM to reclaim space
        analyze: Whether to run ANALYZE to update statistics
        reindex: Whether to rebuild all indexes
    
    Returns:
        Dict with optimization results
    """
    try:
        if not os.path.exists(db_path):
            return {
                "success": False,
                "error": "Database not found",
                "message": f"Database file {db_path} does not exist"
            }
        
        # Get initial database size
        initial_size = os.path.getsize(db_path)
        
        operations_performed = []
        
        with sqlite3.connect(db_path) as conn:
            cursor = conn.cursor()
            
            if vacuum:
                cursor.execute("VACUUM")
                operations_performed.append("VACUUM")
            
            if analyze:
                cursor.execute("ANALYZE")
                operations_performed.append("ANALYZE")
            
            if reindex:
                cursor.execute("REINDEX")
                operations_performed.append("REINDEX")
            
            conn.commit()
        
        # Get final database size
        final_size = os.path.getsize(db_path)
        size_reduction = initial_size - final_size
        
        logger.info(f"Optimized database {db_path}: {operations_performed}")
        
        return {
            "success": True,
            "database": db_path,
            "operations_performed": operations_performed,
            "initial_size_bytes": initial_size,
            "final_size_bytes": final_size,
            "size_reduction_bytes": size_reduction,
            "size_reduction_percentage": (size_reduction / initial_size * 100) if initial_size > 0 else 0,
            "message": f"Database optimization complete: {', '.join(operations_performed)} performed"
        }
        
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "message": f"Failed to optimize database: {str(e)}"
        }


@_lc_tool
@log_tool_wrapper("create_view")
def create_view(
    db_path: str,
    view_name: str,
    query: str,
    description: Optional[str] = None,
    replace_if_exists: bool = False
) -> Dict[str, Any]:
    """
    Create a database view for complex recurring queries.
    
    Args:
        db_path: Path to the database file
        view_name: Name of the view to create
        query: SQL SELECT query that defines the view
        description: Optional description of the view
        replace_if_exists: Whether to replace existing view
    
    Returns:
        Dict with view creation results
    """
    try:
        with sqlite3.connect(db_path) as conn:
            cursor = conn.cursor()
            
            # Check if view exists
            cursor.execute("""
                SELECT name FROM sqlite_master 
                WHERE type='view' AND name=?
            """, (view_name,))
            
            if cursor.fetchone() and not replace_if_exists:
                return {
                    "success": False,
                    "error": "View already exists",
                    "message": f"View '{view_name}' already exists. Use replace_if_exists=True to replace it."
                }
            
            # Drop existing view if replacing
            if replace_if_exists:
                safe_view = _sanitize_identifier(view_name)
                cursor.execute(f"DROP VIEW IF EXISTS {safe_view}")
            
            # Create view
            safe_view = _sanitize_identifier(view_name)
            create_view_sql = f"CREATE VIEW {safe_view} AS {query}"
            cursor.execute(create_view_sql)
            
            # Add description if provided
            if description:
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS view_metadata (
                        view_name TEXT PRIMARY KEY,
                        description TEXT,
                        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                    )
                """)
                cursor.execute("""
                    INSERT OR REPLACE INTO view_metadata (view_name, description)
                    VALUES (?, ?)
                """, (safe_view, description))
            
            conn.commit()
        
        logger.info(f"Created view {safe_view} in {db_path}")
        
        return {
            "success": True,
            "database": db_path,
            "view_name": safe_view,
            "query": query,
            "description": description,
            "message": f"Successfully created view '{safe_view}'"
        }
        
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "message": f"Failed to create view: {str(e)}"
        }


@_lc_tool
@log_tool_wrapper("drop_table_or_view")
def drop_table_or_view(
    db_path: str,
    name: str,
    object_type: str = "table"
) -> Dict[str, Any]:
    """
    Drop a table or view from the database.
    
    Args:
        db_path: Path to the database file
        name: Name of the table or view to drop
        object_type: Type of object - "table" or "view"
    
    Returns:
        Dict with drop operation results
    """
    try:
        safe_name = _sanitize_identifier(name)
        with sqlite3.connect(db_path) as conn:
            cursor = conn.cursor()
            
            # Check if object exists
            cursor.execute(f"""
                SELECT name FROM sqlite_master 
                WHERE type=? AND name=?
            """, (object_type, safe_name))
            
            if not cursor.fetchone():
                return {
                    "success": False,
                    "error": f"{object_type.title()} not found",
                    "message": f"{object_type.title()} '{safe_name}' does not exist"
                }
            
            # Drop the object
            drop_sql = f"DROP {object_type.upper()} {safe_name}"
            cursor.execute(drop_sql)
            
            conn.commit()
        
        logger.info(f"Dropped {object_type} {safe_name} from {db_path}")
        
        return {
            "success": True,
            "database": db_path,
            "object_name": safe_name,
            "object_type": object_type,
            "message": f"Successfully dropped {object_type} '{safe_name}'"
        }
        
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "message": f"Failed to drop {object_type}: {str(e)}"
        }


# Export all tools for agent binding
__all__ = [
    "create_database_table",
    "insert_csv_to_database", 
    "export_table_to_csv",
    "query_database",
    "describe_database_schema",
    "list_database_tables",
    "create_database_index",
    "backup_database",
    "analyze_table_data",
    "merge_csv_files_to_database",
    "get_table_statistics",
    "execute_custom_query",
    "optimize_database",
    "create_view",
    "drop_table_or_view"
]
