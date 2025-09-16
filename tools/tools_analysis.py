from __future__ import annotations

import os
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from pathlib import Path
from typing import Dict, Any, List, Optional, Union
import json
from datetime import datetime
import warnings
import time
from functools import wraps
warnings.filterwarnings('ignore')

# Optional seaborn import
try:
    import seaborn as sns
    HAS_SEABORN = True
except ImportError:
    HAS_SEABORN = False
    sns = None

# Optional LangChain tool decorator support; fall back to plain functions.
try:
    from langchain_core.tools import tool as _lc_tool
    HAS_LANGCHAIN = True
except ImportError:
    HAS_LANGCHAIN = False
    def _lc_tool(func):
        return func

from logs.logger import log_tool_call, log_analysis_operation, log_statistical_test, log_visualization_creation, log_data_preprocessing
from config.logging_config import get_logger
data_loader_logger = get_logger("data_loader", extra={"service":"data"})
analysis_logger = get_logger("analysis", extra={"service":"analysis"})
from tools.response_formatter import ResponseFormatter
from scipy import stats
import json

def log_tool_wrapper(tool_name: str):
    """Decorator to log tool calls with error handling.

    Documentation: tools_analysis.md

    Function Documentation Guidelines:
    - Comprehensive parameter descriptions with types and defaults
    - Return value specifications with data structure details
    - Usage examples for common analysis scenarios
    - Error handling for missing data and invalid inputs
    - Performance considerations for large datasets
    - Visualization output specifications
    - Statistical test assumptions and limitations
    """
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            try:
                result = func(*args, **kwargs)
                log_tool_call(tool_name, kwargs, result, success=True)
                return result
            except Exception as e:
                log_tool_call(tool_name, kwargs, None, success=False, error=str(e))
                raise
        return wrapper
    return decorator
# Analysis Tools - Comprehensive data analysis toolkit providing statistical analysis,
# visualization, correlation analysis, time series analysis, and financial metrics for
# Bittensor subnet data. Serves as the primary analytical engine for the analysis_agent
# and supports multi-agent workflows.
#
# Core Functions:
# - load_csv_data
# - describe_dataset
# - correlation_analysis
# - time_series_analysis
# - comparative_analysis
# - outlier_detection
# - advanced_statistical_analysis
# - financial_performance_analysis
# - data_preprocessing
# - multi_dataset_comparison
# - generate_investment_recommendations
# - performance_ranking
# - create_comprehensive_charts
# - export_analysis_results
# - discover_available_files
# - smart_file_selector
#
# LangChain Tools:
# - load_csv_data()
# - describe_dataset()
# - correlation_analysis()
# - time_series_analysis()
# - comparative_analysis()
# - outlier_detection()
# - advanced_statistical_analysis()
# - financial_performance_analysis()
# - data_preprocessing()
# - multi_dataset_comparison()
# - generate_investment_recommendations()
# - performance_ranking()
# - create_comprehensive_charts()
# - export_analysis_results()
# - discover_available_files()
# - smart_file_selector()
#
# Type: Core
# Status: Production
# Priority: High
# Used by: analysis_agent, strategy_agent, decision_agent, orchestrator_agent

@_lc_tool
def load_csv_data(
    file_path: str,
    date_columns: List[str] = [],
    index_column: Optional[str] = None,
    date_range_filter: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """Load a CSV with automatic parsing, optional indexing, and time-range filtering.

    Args:
        file_path: Full path to CSV (e.g., 'data/analysis_ready/combined_subnets.csv' or 'data/combined/subnets_82_94.csv').
        date_columns: Columns to try parsing as dates.
        index_column: Column name to set as index, if desired.
        date_range_filter: Optional dict with 'start_date' and 'end_date' in YYYY-MM-DD format for time-range analysis.

    Tip:
        Use discover_available_files() or the Data Loader agent to find file paths (prefer files under 'data/analysis_ready').
        For time-range analysis, use date_range_filter={'start_date': '2024-08-01', 'end_date': '2024-09-01'}
    """
    start_time = time.time()
    analysis_logger.info(f"Starting CSV load: {file_path}")
    
    try:
        # Check if file exists
        if not Path(file_path).exists():
            analysis_logger.error(f"File not found: {file_path}")
            return {
                "success": False,
                "error": f"File not found: {file_path}",
                "message": f"The file '{file_path}' does not exist"
            }
        
        analysis_logger.info(f"Loading CSV file: {file_path}")
        # Load the CSV
        df = pd.read_csv(file_path)
        analysis_logger.info(f"CSV loaded: {len(df)} rows, {len(df.columns)} columns")
        
        # Parse date columns
        date_cols_parsed = []
        for col in date_columns:
            if col in df.columns:
                analysis_logger.info(f"Parsing date column: {col}")
                df[col] = pd.to_datetime(df[col], errors='coerce')
                date_cols_parsed.append(col)
        
        # Apply date range filter if specified
        if date_range_filter and date_cols_parsed:
            start_date = date_range_filter.get('start_date')
            end_date = date_range_filter.get('end_date')
            
            if start_date and end_date:
                analysis_logger.info(f"Applying date range filter: {start_date} to {end_date}")
                date_col = date_cols_parsed[0]  # Use first parsed date column
                
                mask = (df[date_col] >= pd.to_datetime(start_date)) & (df[date_col] <= pd.to_datetime(end_date))
                original_rows = len(df)
                df = df[mask]
                filtered_rows = len(df)
                analysis_logger.info(f"Date filter applied: {original_rows} -> {filtered_rows} rows ({filtered_rows/original_rows*100:.1f}%)")
        
        # Set index if specified
        if index_column and index_column in df.columns:
            analysis_logger.info(f"Setting index column: {index_column}")
            df.set_index(index_column, inplace=True)
        
        # Basic info
        info = {
            "rows": len(df),
            "columns": len(df.columns),
            "column_names": df.columns.tolist(),
            "dtypes": df.dtypes.to_dict(),
            "memory_usage_mb": round(df.memory_usage(deep=True).sum() / 1024**2, 2),
            "missing_values": df.isnull().sum().to_dict()
        }
        
        duration = time.time() - start_time
        log_analysis_operation(
            operation="load_csv_data",
            dataset=file_path,
            metrics={
                "rows_processed": len(df),
                "duration_sec": round(duration, 3),
                "parameters": {"date_columns": date_cols_parsed, "index_column": index_column},
                "results_summary": {"memory_mb": info["memory_usage_mb"], "missing_values_total": int(sum(info["missing_values"].values()))},
            },
            success=True,
        )
        
        # Generate basic visualization
        viz_path = None
        try:
            output_path = Path("data/analysis")
            output_path.mkdir(parents=True, exist_ok=True)
            
            # Create data overview chart
            fig, axes = plt.subplots(2, 2, figsize=(15, 12))
            fig.suptitle(f'Data Overview: {Path(file_path).stem}', fontsize=16)
            
            # 1. Data types distribution
            dtype_counts = df.dtypes.value_counts()
            axes[0, 0].pie(dtype_counts.values, labels=dtype_counts.index, autopct='%1.1f%%')
            axes[0, 0].set_title('Data Types Distribution')
            
            # 2. Missing values heatmap
            missing_data = df.isnull().sum()
            if missing_data.sum() > 0:
                missing_data = missing_data[missing_data > 0]
                axes[0, 1].bar(range(len(missing_data)), missing_data.values)
                axes[0, 1].set_xticks(range(len(missing_data)))
                axes[0, 1].set_xticklabels(missing_data.index, rotation=45)
                axes[0, 1].set_title('Missing Values by Column')
                axes[0, 1].set_ylabel('Count')
            else:
                axes[0, 1].text(0.5, 0.5, 'No Missing Values', ha='center', va='center', transform=axes[0, 1].transAxes)
                axes[0, 1].set_title('Missing Values')
            
            # 3. Numeric columns distribution
            numeric_cols = df.select_dtypes(include=[np.number]).columns
            if len(numeric_cols) > 0:
                sample_col = numeric_cols[0]
                axes[1, 0].hist(df[sample_col].dropna(), bins=30, alpha=0.7)
                axes[1, 0].set_title(f'Distribution: {sample_col}')
                axes[1, 0].set_xlabel(sample_col)
                axes[1, 0].set_ylabel('Frequency')
            else:
                axes[1, 0].text(0.5, 0.5, 'No Numeric Columns', ha='center', va='center', transform=axes[1, 0].transAxes)
                axes[1, 0].set_title('Numeric Distribution')
            
            # 4. Dataset size info
            axes[1, 1].bar(['Rows', 'Columns'], [len(df), len(df.columns)])
            axes[1, 1].set_title('Dataset Dimensions')
            axes[1, 1].set_ylabel('Count')
            
            plt.tight_layout()
            
            timestamp = datetime.now().strftime("%Y%m%d_%H%M")
            viz_filename = f"data_overview_{Path(file_path).stem}_{timestamp}.png"
            viz_path = output_path / viz_filename
            plt.savefig(viz_path, dpi=300, bbox_inches='tight')
            plt.close()
            
            log_visualization_creation(
                chart_type="data_overview",
                output_path=str(viz_path),
                data_points=len(df),
                success=True,
            )
        except Exception as viz_error:
            analysis_logger.warning(f"Failed to create data overview visualization: {viz_error}")
        
        payload = {
            "success": True,
            "data": df.to_dict(orient="records")[:5],  # First 5 rows as preview
            "info": info,
            "file_path": file_path,
            "visualization_path": str(viz_path) if viz_path else None,
            "message": f"Successfully loaded {info['rows']} rows and {info['columns']} columns from {file_path}"
        }
        try:
            payload["frontend"] = ResponseFormatter.frontend_payload(
                output_type="data_overview",
                data={"info": info, "visualization": str(viz_path) if viz_path else None},
                message=payload["message"],
                success=True
            )
        except Exception:
            pass
        return payload
    except Exception as e:
        duration = time.time() - start_time
        log_analysis_operation(
            operation="load_csv_data",
            dataset=file_path,
            metrics={"duration_sec": round(duration, 3), "error": str(e)},
            success=False,
        )
        return {
            "success": False,
            "error": str(e),
            "file_path": file_path,
            "message": f"Failed to load CSV: {str(e)}"
        }


@_lc_tool
@log_tool_wrapper("describe_dataset")
def describe_dataset(
    file_path: str,
    include_categorical: bool = True,
) -> Dict[str, Any]:
    """Generate comprehensive statistical summary of dataset. Args: file_path, include_categorical."""
    try:
        df = pd.read_csv(file_path, index_col=0, parse_dates=True)
        
        # Basic info
        basic_stats = {
            "shape": df.shape,
            "columns": list(df.columns),
            "dtypes": {col: str(dtype) for col, dtype in df.dtypes.items()},
            "missing_values": df.isnull().sum().to_dict(),
            "memory_usage_mb": round(df.memory_usage(deep=True).sum() / 1024**2, 2)
        }
        
        # Numerical statistics
        numeric_cols = df.select_dtypes(include=[np.number]).columns
        numerical_stats = {}
        if len(numeric_cols) > 0:
            desc = df[numeric_cols].describe()
            numerical_stats = desc.to_dict()
        
        # Categorical statistics
        categorical_stats = {}
        if include_categorical:
            cat_cols = df.select_dtypes(include=['object']).columns
            for col in cat_cols:
                categorical_stats[col] = {
                    "unique_values": df[col].nunique(),
                    "most_frequent": df[col].mode().iloc[0] if not df[col].empty else None,
                    "frequency": df[col].value_counts().head(5).to_dict()
                }
        
        payload = {
            "success": True,
            "basic_stats": basic_stats,
            "numerical_stats": numerical_stats,
            "categorical_stats": categorical_stats,
            "file_path": file_path,
            "message": f"Generated comprehensive statistics for {Path(file_path).name}"
        }
        try:
            payload["frontend"] = ResponseFormatter.frontend_payload(
                output_type="analysis_report",
                data={"basic": basic_stats, "numeric": numerical_stats, "categorical": categorical_stats},
                message=payload["message"]
            )
        except Exception:
            pass
        return payload
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "file_path": file_path,
            "message": f"Failed to describe dataset: {str(e)}"
        }


@_lc_tool
@log_tool_wrapper("correlation_analysis")
def correlation_analysis(
    file_path: str,
    method: str = "pearson",
    min_correlation: float = 0.1,
    save_heatmap: bool = True,
    output_dir: str = "data/analysis",
) -> Dict[str, Any]:
    """Perform correlation analysis on numerical columns. Args: file_path, method, min_correlation, save_heatmap, output_dir."""
    start_time = time.time()
    analysis_logger.info(f"Starting correlation analysis: {file_path} using {method} method")
    
    try:
        analysis_logger.info(f"Loading data for correlation analysis: {file_path}")
        df = pd.read_csv(file_path, index_col=0, parse_dates=True)
        numeric_df = df.select_dtypes(include=[np.number])
        analysis_logger.info(f"Found {len(numeric_df.columns)} numerical columns for correlation")
        
        if numeric_df.empty:
            analysis_logger.error("No numerical columns found for correlation analysis")
            return {
                "success": False,
                "error": "No numerical columns found for correlation analysis",
                "message": "Dataset contains no numerical data"
            }
        
        # Calculate correlation matrix
        analysis_logger.info(f"Computing {method} correlation matrix for {len(numeric_df.columns)} variables")
        corr_matrix = numeric_df.corr(method=method)
        
        # Find strong correlations
        analysis_logger.info(f"Identifying correlations >= {min_correlation}")
        strong_correlations = []
        for i in range(len(corr_matrix.columns)):
            for j in range(i+1, len(corr_matrix.columns)):
                corr_val = corr_matrix.iloc[i, j]
                if abs(corr_val) >= min_correlation:
                    strong_correlations.append({
                        "variable1": corr_matrix.columns[i],
                        "variable2": corr_matrix.columns[j],
                        "correlation": round(corr_val, 4)
                    })
        
        # Sort by absolute correlation strength
        strong_correlations.sort(key=lambda x: abs(x["correlation"]), reverse=True)
        analysis_logger.info(f"Found {len(strong_correlations)} significant correlations")
        
        # Save heatmap if requested
        heatmap_path = None
        if save_heatmap:
            analysis_logger.info("Creating correlation heatmap visualization")
            output_path = Path(output_dir)
            output_path.mkdir(parents=True, exist_ok=True)
            
            plt.figure(figsize=(12, 10))
            if HAS_SEABORN:
                sns.heatmap(corr_matrix, annot=True, cmap='coolwarm', center=0, 
                           square=True, fmt='.2f')
            else:
                # Fallback to matplotlib imshow
                plt.imshow(corr_matrix, cmap='coolwarm', aspect='auto')
                plt.colorbar()
                # Add correlation values as text
                for i in range(len(corr_matrix.columns)):
                    for j in range(len(corr_matrix.columns)):
                        plt.text(j, i, f'{corr_matrix.iloc[i, j]:.2f}', 
                               ha='center', va='center')
            
            plt.title(f'Correlation Matrix ({method.title()})')
            plt.xticks(range(len(corr_matrix.columns)), corr_matrix.columns, rotation=45)
            plt.yticks(range(len(corr_matrix.columns)), corr_matrix.columns)
            plt.tight_layout()
            
            timestamp = datetime.now().strftime("%Y%m%d_%H%M")
            heatmap_filename = f"correlation_heatmap_{Path(file_path).stem}_{timestamp}.png"
            heatmap_path = output_path / heatmap_filename
            plt.savefig(heatmap_path, dpi=300, bbox_inches='tight')
            plt.close()
            
            log_visualization_creation(
                chart_type="correlation_heatmap",
                output_path=str(heatmap_path),
                data_points=int(len(numeric_df.columns)),
                success=True,
            )
        
        duration = time.time() - start_time
        log_analysis_operation(
            operation="correlation_analysis",
            dataset=file_path,
            metrics={
                "rows_processed": len(df),
                "duration_sec": round(duration, 3),
                "parameters": {"method": method, "min_correlation": min_correlation, "save_heatmap": save_heatmap},
                "results_summary": {"strong_correlations": len(strong_correlations), "variables_analyzed": int(len(numeric_df.columns))},
            },
            success=True,
        )
        
        payload = {
            "success": True,
            "correlation_matrix": corr_matrix.to_dict(),
            "strong_correlations": strong_correlations,
            "method": method,
            "min_correlation_threshold": min_correlation,
            "heatmap_path": str(heatmap_path) if heatmap_path else None,
            "file_path": file_path,
            "message": f"Found {len(strong_correlations)} correlations >= {min_correlation} using {method} method"
        }
        try:
            payload["frontend"] = ResponseFormatter.frontend_payload(
                output_type="analysis_report",
                data={
                    "strong_correlations": strong_correlations,
                    "heatmap": str(heatmap_path) if heatmap_path else null
                },
                message=payload["message"]
            )
        except Exception:
            pass
        return payload
    except Exception as e:
        duration = time.time() - start_time
        log_analysis_operation(
            operation="correlation_analysis",
            dataset=file_path,
            metrics={"duration_sec": round(duration, 3), "error": str(e)},
            success=False,
        )
        return {
            "success": False,
            "error": str(e),
            "file_path": file_path,
            "message": f"Failed correlation analysis: {str(e)}"
        }


@_lc_tool
@log_tool_wrapper("create_comprehensive_charts")
def create_comprehensive_charts(
    file_path: str,
    chart_types: List[str] = ["line", "bar", "scatter", "histogram", "boxplot"],
    columns: Optional[List[str]] = None,
    output_dir: str = "data/analysis",
    save_summary: bool = True,
) -> Dict[str, Any]:
    """Create comprehensive charts and graphs for data visualization. Args: file_path, chart_types, columns, output_dir, save_summary."""
    start_time = time.time()
    analysis_logger.info(f"Starting comprehensive chart creation: {file_path}")
    
    try:
        # Load data
        analysis_logger.info(f"Loading data for chart creation: {file_path}")
        df = pd.read_csv(file_path, index_col=0, parse_dates=True)
        
        # Select columns for analysis
        if columns is None:
            numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
            columns = numeric_cols[:5]  # Limit to first 5 numeric columns
        else:
            columns = [col for col in columns if col in df.columns]
        
        if not columns:
            return {
                "success": False,
                "error": "No valid columns found for chart creation",
                "message": "No numeric columns available for visualization"
            }
        
        analysis_logger.info(f"Creating {len(chart_types)} chart types for {len(columns)} columns")
        
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)
        
        created_charts = []
        timestamp = datetime.now().strftime("%Y%m%d_%H%M")
        
        # 1. Line Charts (Time Series)
        if "line" in chart_types and len(columns) > 0:
            analysis_logger.info("Creating line charts")
            fig, axes = plt.subplots(len(columns), 1, figsize=(12, 4*len(columns)))
            if len(columns) == 1:
                axes = [axes]
            
            for i, col in enumerate(columns):
                if col in df.columns:
                    axes[i].plot(df.index, df[col], linewidth=2, alpha=0.8)
                    axes[i].set_title(f'{col} Over Time')
                    axes[i].set_ylabel(col)
                    axes[i].grid(True, alpha=0.3)
            
            plt.tight_layout()
            line_path = output_path / f"line_charts_{Path(file_path).stem}_{timestamp}.png"
            plt.savefig(line_path, dpi=300, bbox_inches='tight')
            plt.close()
            created_charts.append({"type": "line", "path": str(line_path), "columns": columns})
        
        # 2. Bar Charts (Comparison)
        if "bar" in chart_types and len(columns) > 0:
            analysis_logger.info("Creating bar charts")
            fig, axes = plt.subplots(1, min(len(columns), 3), figsize=(15, 5))
            if len(columns) == 1:
                axes = [axes]
            elif len(columns) == 2:
                axes = axes.flatten()
            
            for i, col in enumerate(columns[:3]):
                if col in df.columns:
                    # Create bar chart of top/bottom values
                    col_data = df[col].dropna()
                    if len(col_data) > 10:
                        top_values = col_data.nlargest(10)
                        axes[i].bar(range(len(top_values)), top_values.values)
                        axes[i].set_title(f'Top 10 Values: {col}')
                        axes[i].set_ylabel(col)
                        axes[i].set_xticks(range(len(top_values)))
                        axes[i].set_xticklabels([str(idx)[:10] for idx in top_values.index], rotation=45)
            
            plt.tight_layout()
            bar_path = output_path / f"bar_charts_{Path(file_path).stem}_{timestamp}.png"
            plt.savefig(bar_path, dpi=300, bbox_inches='tight')
            plt.close()
            created_charts.append({"type": "bar", "path": str(bar_path), "columns": columns[:3]})
        
        # 3. Scatter Plots (Relationships)
        if "scatter" in chart_types and len(columns) >= 2:
            analysis_logger.info("Creating scatter plots")
            n_plots = min(3, len(columns) - 1)
            fig, axes = plt.subplots(1, n_plots, figsize=(5*n_plots, 5))
            if n_plots == 1:
                axes = [axes]
            
            for i in range(n_plots):
                if i+1 < len(columns):
                    x_col, y_col = columns[0], columns[i+1]
                    axes[i].scatter(df[x_col], df[y_col], alpha=0.6)
                    axes[i].set_xlabel(x_col)
                    axes[i].set_ylabel(y_col)
                    axes[i].set_title(f'{x_col} vs {y_col}')
                    axes[i].grid(True, alpha=0.3)
            
            plt.tight_layout()
            scatter_path = output_path / f"scatter_plots_{Path(file_path).stem}_{timestamp}.png"
            plt.savefig(scatter_path, dpi=300, bbox_inches='tight')
            plt.close()
            created_charts.append({"type": "scatter", "path": str(scatter_path), "columns": columns[:n_plots+1]})
        
        # 4. Histograms (Distributions)
        if "histogram" in chart_types and len(columns) > 0:
            analysis_logger.info("Creating histograms")
            n_cols = min(4, len(columns))
            fig, axes = plt.subplots(2, 2, figsize=(12, 10))
            axes = axes.flatten()
            
            for i, col in enumerate(columns[:n_cols]):
                if col in df.columns:
                    axes[i].hist(df[col].dropna(), bins=30, alpha=0.7, edgecolor='black')
                    axes[i].set_title(f'Distribution: {col}')
                    axes[i].set_xlabel(col)
                    axes[i].set_ylabel('Frequency')
                    axes[i].grid(True, alpha=0.3)
            
            # Hide unused subplots
            for i in range(n_cols, 4):
                axes[i].set_visible(False)
            
            plt.tight_layout()
            hist_path = output_path / f"histograms_{Path(file_path).stem}_{timestamp}.png"
            plt.savefig(hist_path, dpi=300, bbox_inches='tight')
            plt.close()
            created_charts.append({"type": "histogram", "path": str(hist_path), "columns": columns[:n_cols]})
        
        # 5. Box Plots (Outlier Detection)
        if "boxplot" in chart_types and len(columns) > 0:
            analysis_logger.info("Creating box plots")
            fig, ax = plt.subplots(1, 1, figsize=(12, 6))
            
            # Normalize data for better visualization
            plot_data = []
            plot_labels = []
            for col in columns[:6]:  # Limit to 6 columns
                if col in df.columns:
                    col_data = df[col].dropna()
                    if len(col_data) > 0:
                        plot_data.append(col_data)
                        plot_labels.append(col)
            
            if plot_data:
                ax.boxplot(plot_data, labels=plot_labels)
                ax.set_title('Box Plots - Outlier Detection')
                ax.set_ylabel('Values')
                plt.xticks(rotation=45)
                ax.grid(True, alpha=0.3)
            
            plt.tight_layout()
            box_path = output_path / f"boxplots_{Path(file_path).stem}_{timestamp}.png"
            plt.savefig(box_path, dpi=300, bbox_inches='tight')
            plt.close()
            created_charts.append({"type": "boxplot", "path": str(box_path), "columns": plot_labels})
        
        # Generate text summary
        summary_path = None
        if save_summary:
            analysis_logger.info("Generating text summary")
            summary_content = f"""
# Comprehensive Chart Analysis Report
Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
Dataset: {Path(file_path).name}

## Dataset Overview
- Total Rows: {len(df):,}
- Total Columns: {len(df.columns)}
- Analyzed Columns: {', '.join(columns)}
- Charts Created: {len(created_charts)}

## Chart Summary
"""
            for ch in created_charts:
                summary_content += f"- {ch['type']}: {', '.join(ch.get('columns', []))} -> {ch['path']}\n"
            summary_path = output_path / f"summary_{Path(file_path).stem}_{timestamp}.md"
            with open(summary_path, 'w', encoding='utf-8') as f:
                f.write(summary_content)

        # Final payload
        payload = {
            "success": True,
            "charts": created_charts,
            "summary_file": str(summary_path) if summary_path else None,
            "message": f"Created {len(created_charts)} chart artifacts"
        }
        try:
            payload["frontend"] = ResponseFormatter.frontend_payload(
                output_type="analysis_charts",
                data={"charts": created_charts, "summary": str(summary_path) if summary_path else None},
                message=payload["message"]
            )
        except Exception:
            pass
        return payload
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "file_path": file_path,
            "message": f"Failed to create comprehensive charts: {str(e)}"
        }

@_lc_tool
@log_tool_wrapper("time_series_analysis")
def time_series_analysis(
    file_path: str,
    value_columns: Optional[List[str]] = None,
    window: int = 10,
    output_dir: str = "data/analysis",
    save_plot: bool = True,
) -> Dict[str, Any]:
    """Basic time series analysis for numeric columns.

    Args:
        file_path: Path to CSV with a datetime index or a first column that can be parsed as dates.
        value_columns: Subset of numeric columns to analyze; if None, auto-detect numeric columns.
        window: Rolling window size for moving average and volatility.
        output_dir: Directory to save plots.
        save_plot: Whether to save a line chart of values and rolling means.
    """
    start_time = time.time()
    analysis_logger.info(f"Starting time_series_analysis: {file_path}")

    try:
        # Load CSV trying to parse index as datetime
        try:
            df = pd.read_csv(file_path, index_col=0, parse_dates=True)
        except Exception:
            df = pd.read_csv(file_path)
            # Try to parse the first column as datetime and set as index
            first_col = df.columns[0]
            df[first_col] = pd.to_datetime(df[first_col], errors='coerce')
            if df[first_col].notna().any():
                df.set_index(first_col, inplace=True)

        numeric_df = df.select_dtypes(include=[np.number])
        if value_columns:
            numeric_df = numeric_df[[c for c in value_columns if c in numeric_df.columns]]

        if numeric_df.empty:
            return {
                "success": False,
                "error": "No numeric columns found for time series analysis",
                "available_columns": list(df.columns),
            }

        # Compute rolling stats and returns for the first column as representative
        primary_col = numeric_df.columns[0]
        series = numeric_df[primary_col].astype(float)
        rolling_mean = series.rolling(window=window, min_periods=max(1, window//2)).mean()
        rolling_vol = series.pct_change().rolling(window=window, min_periods=max(1, window//2)).std() * np.sqrt(window)
        returns = series.pct_change()

        # Save plot
        plot_path = None
        if save_plot:
            output_path = Path(output_dir)
            output_path.mkdir(parents=True, exist_ok=True)
            plt.figure(figsize=(12, 6))
            try:
                plt.plot(series.index, series.values, label=f"{primary_col}", alpha=0.8)
                plt.plot(rolling_mean.index, rolling_mean.values, label=f"{primary_col} {window}-MA", alpha=0.9)
                plt.title(f"Time Series: {primary_col}")
                plt.xlabel("Time")
                plt.ylabel(primary_col)
                plt.grid(True, alpha=0.3)
                plt.legend()
                timestamp = datetime.now().strftime("%Y%m%d_%H%M")
                plot_path = output_path / f"timeseries_{Path(file_path).stem}_{primary_col}_{timestamp}.png"
                plt.tight_layout()
                plt.savefig(plot_path, dpi=300, bbox_inches='tight')
            finally:
                plt.close()

        summary = {
            "column": primary_col,
            "window": window,
            "count": int(series.count()),
            "mean": float(series.mean()) if series.count() else None,
            "std": float(series.std()) if series.count() else None,
            "min": float(series.min()) if series.count() else None,
            "max": float(series.max()) if series.count() else None,
            "rolling_volatility": float(rolling_vol.iloc[-1]) if not rolling_vol.dropna().empty else None,
            "last_return": float(returns.iloc[-1]) if not returns.dropna().empty else None,
        }

        payload = {
            "success": True,
            "file_path": file_path,
            "analyzed_columns": list(numeric_df.columns if value_columns is None else numeric_df.columns),
            "primary_summary": summary,
            "plot_path": str(plot_path) if plot_path else None,
            "message": f"Time series analysis completed for {primary_col}"
        }
        try:
            payload["frontend"] = ResponseFormatter.frontend_payload(
                output_type="analysis_timeseries",
                data={"summary": summary, "plot": str(plot_path) if plot_path else None},
                message=payload["message"],
                success=True,
            )
        except Exception:
            pass

        duration = time.time() - start_time
        log_analysis_operation(
            operation="time_series_analysis",
            dataset=file_path,
            metrics={
                "rows_processed": len(df),
                "duration_sec": round(duration, 3),
                "parameters": {"window": window, "columns": list(numeric_df.columns)},
                "results_summary": {"primary_col": primary_col},
            },
            success=True,
        )
        return payload
    except Exception as e:
        duration = time.time() - start_time
        log_analysis_operation(
            operation="time_series_analysis",
            dataset=file_path,
            metrics={"duration_sec": round(duration, 3), "error": str(e)},
            success=False,
        )
        return {
            "success": False,
            "error": str(e),
            "file_path": file_path,
            "message": f"Failed time series analysis: {str(e)}",
        }

@_lc_tool
@log_tool_wrapper("comparative_analysis")
def comparative_analysis(
    file_path: str,
    group_column: str,
    value_columns: List[str],
    analysis_type: str = "summary",
    save_plots: bool = True,
    output_dir: str = "data/analysis",
) -> Dict[str, Any]:
    """Compare groups across different metrics. Args: file_path, group_column, value_columns, analysis_type, save_plots, output_dir."""
    try:
        df = pd.read_csv(file_path, index_col=0, parse_dates=True)
        
        # Validate columns
        missing_cols = [col for col in [group_column] + value_columns if col not in df.columns]
        if missing_cols:
            return {
                "success": False,
                "error": f"Missing columns: {missing_cols}",
                "available_columns": list(df.columns),
                "message": f"Columns {missing_cols} not found in dataset"
            }
        
        # Group analysis
        grouped = df.groupby(group_column)
        group_stats = {}
        
        for value_col in value_columns:
            if analysis_type == "summary":
                stats = grouped[value_col].agg(['count', 'mean', 'std', 'min', 'max']).round(4)
            elif analysis_type == "detailed":
                stats = grouped[value_col].describe().round(4)
            else:
                stats = grouped[value_col].agg(['mean', 'std']).round(4)
            
            group_stats[value_col] = stats.to_dict()
        
        # Calculate group comparisons
        comparisons = {}
        for value_col in value_columns:
            group_means = grouped[value_col].mean()
            best_group = group_means.idxmax()
            worst_group = group_means.idxmin()
            
            comparisons[value_col] = {
                "best_performing_group": best_group,
                "best_value": float(group_means[best_group]),
                "worst_performing_group": worst_group,
                "worst_value": float(group_means[worst_group]),
                "performance_gap": float(group_means[best_group] - group_means[worst_group])
            }
        
        # Save plots if requested
        plots_saved = []
        if save_plots:
            output_path = Path(output_dir)
            output_path.mkdir(parents=True, exist_ok=True)
            
            # Create comparison plots
            n_cols = len(value_columns)
            fig, axes = plt.subplots(1, n_cols, figsize=(6*n_cols, 6))
            if n_cols == 1:
                axes = [axes]
            
            for i, value_col in enumerate(value_columns):
                grouped[value_col].mean().plot(kind='bar', ax=axes[i])
                axes[i].set_title(f'{value_col} by {group_column}')
                axes[i].set_ylabel(value_col)
                axes[i].tick_params(axis='x', rotation=45)
            
            plt.tight_layout()
            plot_path = output_path / f"comparative_{group_column}_{Path(file_path).stem}.png"
            plt.savefig(plot_path, dpi=300, bbox_inches='tight')
            plt.close()
            plots_saved.append(str(plot_path))
        
        payload = {
            "success": True,
            "group_statistics": group_stats,
            "group_comparisons": comparisons,
            "group_column": group_column,
            "value_columns": value_columns,
            "unique_groups": list(df[group_column].unique()),
            "plots_saved": plots_saved,
            "message": f"Compared {len(df[group_column].unique())} groups across {len(value_columns)} metrics"
        }
        try:
            payload["frontend"] = ResponseFormatter.frontend_payload(
                output_type="analysis_comparative",
                data={"comparisons": comparisons, "groups": list(df[group_column].unique()), "plots": plots_saved},
                message=payload["message"]
            )
        except Exception:
            pass
        return payload
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "file_path": file_path,
            "message": f"Failed comparative analysis: {str(e)}"
        }


@_lc_tool
@log_tool_wrapper("outlier_detection")
def outlier_detection(
    file_path: str,
    columns: Optional[List[str]] = None,
    method: str = "iqr",
    threshold: float = 1.5,
    save_results: bool = True,
    output_dir: str = "data/analysis",
) -> Dict[str, Any]:
    """Detect outliers using statistical methods. Args: file_path, columns, method, threshold, save_results, output_dir."""
    try:
        df = pd.read_csv(file_path, index_col=0, parse_dates=True)
        
        # Select numerical columns if none specified
        if columns is None:
            columns = list(df.select_dtypes(include=[np.number]).columns)
        
        if not columns:
            return {
                "success": False,
                "error": "No numerical columns available for outlier detection",
                "message": "Dataset contains no numerical data"
            }
        
        outlier_results = {}
        outlier_indices = set()
        
        for col in columns:
            if col not in df.columns:
                continue
                
            col_data = df[col].dropna()
            
            if method == "iqr":
                Q1 = col_data.quantile(0.25)
                Q3 = col_data.quantile(0.75)
                IQR = Q3 - Q1
                lower_bound = Q1 - threshold * IQR
                upper_bound = Q3 + threshold * IQR
                outliers = col_data[(col_data < lower_bound) | (col_data > upper_bound)]
            
            elif method == "zscore":
                z_scores = np.abs((col_data - col_data.mean()) / col_data.std())
                outliers = col_data[z_scores > threshold]
            
            elif method == "modified_zscore":
                median = col_data.median()
                mad = np.median(np.abs(col_data - median))
                modified_z_scores = 0.6745 * (col_data - median) / mad
                outliers = col_data[np.abs(modified_z_scores) > threshold]
            
            else:
                return {
                    "success": False,
                    "error": f"Unknown method: {method}",
                    "available_methods": ["iqr", "zscore", "modified_zscore"],
                    "message": f"Method '{method}' not supported"
                }
            
            outlier_results[col] = {
                "outlier_count": len(outliers),
                "outlier_percentage": round(len(outliers) / len(col_data) * 100, 2),
                "outlier_values": outliers.tolist()[:10],  # Limit to first 10
                "outlier_indices": outliers.index.tolist()[:10]
            }
            
            outlier_indices.update(outliers.index)
        
        # Save outlier report if requested
        report_path = None
        if save_results:
            output_path = Path(output_dir)
            output_path.mkdir(parents=True, exist_ok=True)
            
            # Create outlier DataFrame
            outlier_df = df.loc[list(outlier_indices)]
            report_path = output_path / f"outliers_{method}_{Path(file_path).stem}.csv"
            outlier_df.to_csv(report_path)
        
        analysis_data = {
            "success": True,
            "outlier_results": outlier_results,
            "method": method,
            "threshold": threshold,
            "total_outlier_rows": len(outlier_indices),
            "outlier_percentage": round(len(outlier_indices) / len(df) * 100, 2),
            "report_saved": report_path is not None,
            "report_path": str(report_path) if report_path else None
        }
        
        formatted_analysis = ResponseFormatter.format_analysis_results(analysis_data)
        return ResponseFormatter.format_analysis_response(
            operation="detect_outliers",
            success=True,
            data=formatted_analysis,
            message=f"Detected {len(outlier_indices)} outlier rows using {method} method"
        ).to_dict()
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "file_path": file_path,
            "message": f"Failed outlier detection: {str(e)}"
        }


@_lc_tool
@log_tool_wrapper("export_analysis_results")
def export_analysis_results(
    results_data: Dict[str, Any],
    output_filename: str,
    output_format: str = "csv",
    output_dir: str = "data/analysis",
) -> Dict[str, Any]:
    """Export analysis results to various formats. Args: results_data, output_filename, output_format, output_dir."""
    try:
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)
        
        file_path = output_path / f"{output_filename}.{output_format}"
        
        if output_format == "csv":
            # Convert dict to DataFrame if possible
            if isinstance(results_data, dict):
                df = pd.DataFrame([results_data])
            else:
                df = pd.DataFrame(results_data)
            df.to_csv(file_path, index=False)
        
        elif output_format == "json":
            import json
            with open(file_path, 'w') as f:
                json.dump(results_data, f, indent=2, default=str)
        
        elif output_format == "xlsx":
            if isinstance(results_data, dict):
                df = pd.DataFrame([results_data])
            else:
                df = pd.DataFrame(results_data)
            df.to_excel(file_path, index=False)
        
        else:
            return {
                "success": False,
                "error": f"Unsupported format: {output_format}",
                "supported_formats": ["csv", "json", "xlsx"],
                "message": f"Format '{output_format}' not supported"
            }
        
        payload = {
            "success": True,
            "file_path": str(file_path),
            "output_format": output_format,
            "file_size_kb": round(file_path.stat().st_size / 1024, 2),
            "message": f"Exported analysis results to {file_path.name}"
        }
        try:
            payload["frontend"] = ResponseFormatter.frontend_payload(
                output_type="analysis_export",
                data={"file": str(file_path), "format": output_format, "size_kb": round(file_path.stat().st_size / 1024, 2)},
                message=payload["message"]
            )
        except Exception:
            pass
        return payload
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "output_filename": output_filename,
            "message": f"Failed to export results: {str(e)}"
        }


@_lc_tool
@log_tool_wrapper("advanced_statistical_analysis")
def advanced_statistical_analysis(
    file_path: str,
    columns: Optional[List[str]] = None,
    test_normality: bool = True,
    fit_distributions: bool = True,
    confidence_level: float = 0.95,
    output_dir: str = "data/analysis",
) -> Dict[str, Any]:
    """Perform advanced statistical analysis including normality tests and distribution fitting. Args: file_path, columns, test_normality, fit_distributions, confidence_level, output_dir."""
    try:
        df = pd.read_csv(file_path, index_col=0, parse_dates=True)
        
        # Select numerical columns if none specified
        if columns is None:
            columns = list(df.select_dtypes(include=[np.number]).columns)
        
        if not columns:
            return {
                "success": False,
                "error": "No numerical columns available for statistical analysis",
                "message": "Dataset contains no numerical data"
            }
        
        statistical_results = {}
        
        for col in columns:
            if col not in df.columns:
                continue
                
            col_data = df[col].dropna()
            if len(col_data) < 3:
                continue
            
            col_stats = {
                "basic_stats": {
                    "mean": float(col_data.mean()),
                    "median": float(col_data.median()),
                    "std": float(col_data.std()),
                    "skewness": float(stats.skew(col_data)),
                    "kurtosis": float(stats.kurtosis(col_data)),
                    "min": float(col_data.min()),
                    "max": float(col_data.max()),
                    "range": float(col_data.max() - col_data.min())
                }
            }
            
            # Normality tests
            if test_normality and len(col_data) >= 8:
                shapiro_stat, shapiro_p = stats.shapiro(col_data[:5000])  # Limit for large datasets
                ks_stat, ks_p = stats.kstest(col_data, 'norm', args=(col_data.mean(), col_data.std()))
                
                col_stats["normality_tests"] = {
                    "shapiro_wilk": {"statistic": float(shapiro_stat), "p_value": float(shapiro_p), "is_normal": shapiro_p > (1-confidence_level)},
                    "kolmogorov_smirnov": {"statistic": float(ks_stat), "p_value": float(ks_p), "is_normal": ks_p > (1-confidence_level)}
                }
            
            # Distribution fitting
            if fit_distributions:
                distributions_to_test = [stats.norm, stats.lognorm, stats.expon, stats.gamma]
                best_fit = None
                best_aic = float('inf')
                
                distribution_fits = {}
                for dist in distributions_to_test:
                    try:
                        params = dist.fit(col_data)
                        # Calculate AIC (Akaike Information Criterion)
                        log_likelihood = np.sum(dist.logpdf(col_data, *params))
                        aic = 2 * len(params) - 2 * log_likelihood
                        
                        distribution_fits[dist.name] = {
                            "parameters": [float(p) for p in params],
                            "aic": float(aic),
                            "log_likelihood": float(log_likelihood)
                        }
                        
                        if aic < best_aic:
                            best_aic = aic
                            best_fit = dist.name
                    except:
                        continue
                
                col_stats["distribution_fitting"] = {
                    "fitted_distributions": distribution_fits,
                    "best_fit": best_fit,
                    "best_aic": float(best_aic)
                }
            
            statistical_results[col] = col_stats
        
        return {
            "success": True,
            "statistical_results": statistical_results,
            "confidence_level": confidence_level,
            "columns_analyzed": list(statistical_results.keys()),
            "message": f"Advanced statistical analysis completed for {len(statistical_results)} columns"
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "file_path": file_path,
            "message": f"Failed advanced statistical analysis: {str(e)}"
        }


@_lc_tool
@log_tool_wrapper("financial_performance_analysis")
def financial_performance_analysis(
    file_path: str,
    price_column: str,
    volume_column: Optional[str] = None,
    benchmark_column: Optional[str] = None,
    risk_free_rate: float = 0.02,
    save_plots: bool = True,
    output_dir: str = "data/analysis",
) -> Dict[str, Any]:
    """Calculate financial performance metrics like Sharpe ratio, drawdown, volatility. Args: file_path, price_column, volume_column, benchmark_column, risk_free_rate, save_plots, output_dir."""
    try:
        df = pd.read_csv(file_path, index_col=0, parse_dates=True)
        
        if price_column not in df.columns:
            return {
                "success": False,
                "error": f"Price column '{price_column}' not found",
                "available_columns": list(df.columns),
                "message": f"Column '{price_column}' does not exist"
            }
        
        prices = df[price_column].dropna()
        returns = prices.pct_change().dropna()
        
        # Basic performance metrics
        performance_metrics = {
            "total_return": float((prices.iloc[-1] / prices.iloc[0] - 1) * 100),
            "annualized_return": float(returns.mean() * 252 * 100),  # Assuming daily data
            "volatility": float(returns.std() * np.sqrt(252) * 100),
            "sharpe_ratio": float((returns.mean() * 252 - risk_free_rate) / (returns.std() * np.sqrt(252))),
            "max_return": float(returns.max() * 100),
            "min_return": float(returns.min() * 100),
            "positive_days": int((returns > 0).sum()),
            "negative_days": int((returns < 0).sum()),
            "win_rate": float((returns > 0).mean() * 100)
        }
        
        # Drawdown analysis
        cumulative_returns = (1 + returns).cumprod()
        rolling_max = cumulative_returns.expanding().max()
        drawdown = (cumulative_returns - rolling_max) / rolling_max
        
        drawdown_metrics = {
            "max_drawdown": float(drawdown.min() * 100),
            "current_drawdown": float(drawdown.iloc[-1] * 100),
            "avg_drawdown": float(drawdown[drawdown < 0].mean() * 100),
            "drawdown_periods": int((drawdown < -0.05).sum()),  # Periods with >5% drawdown
        }
        
        # Risk metrics
        risk_metrics = {
            "value_at_risk_95": float(np.percentile(returns, 5) * 100),
            "value_at_risk_99": float(np.percentile(returns, 1) * 100),
            "expected_shortfall_95": float(returns[returns <= np.percentile(returns, 5)].mean() * 100),
            "downside_deviation": float(returns[returns < 0].std() * np.sqrt(252) * 100)
        }
        
        # Calculate Sortino ratio
        downside_returns = returns[returns < 0]
        if len(downside_returns) > 0:
            sortino_ratio = (returns.mean() * 252 - risk_free_rate) / (downside_returns.std() * np.sqrt(252))
            risk_metrics["sortino_ratio"] = float(sortino_ratio)
        
        # Volume analysis if available
        volume_metrics = {}
        if volume_column and volume_column in df.columns:
            volume = df[volume_column].dropna()
            volume_metrics = {
                "avg_volume": float(volume.mean()),
                "volume_volatility": float(volume.std()),
                "max_volume": float(volume.max()),
                "volume_trend": "increasing" if volume.iloc[-10:].mean() > volume.iloc[:10].mean() else "decreasing"
            }
        
        # Benchmark comparison if available
        benchmark_metrics = {}
        if benchmark_column and benchmark_column in df.columns:
            benchmark_prices = df[benchmark_column].dropna()
            benchmark_returns = benchmark_prices.pct_change().dropna()
            
            # Align returns for comparison
            aligned_returns = returns.align(benchmark_returns, join='inner')[0]
            aligned_benchmark = returns.align(benchmark_returns, join='inner')[1]
            
            if len(aligned_returns) > 0:
                correlation = aligned_returns.corr(aligned_benchmark)
                beta = aligned_returns.cov(aligned_benchmark) / aligned_benchmark.var()
                alpha = (aligned_returns.mean() - beta * aligned_benchmark.mean()) * 252
                
                benchmark_metrics = {
                    "correlation": float(correlation),
                    "beta": float(beta),
                    "alpha": float(alpha * 100),
                    "tracking_error": float((aligned_returns - aligned_benchmark).std() * np.sqrt(252) * 100)
                }
        
        # Save plots if requested
        plots_saved = []
        if save_plots:
            output_path = Path(output_dir)
            output_path.mkdir(parents=True, exist_ok=True)
            
            fig, axes = plt.subplots(2, 2, figsize=(15, 12))
            
            # Price chart
            axes[0, 0].plot(prices.index, prices.values)
            axes[0, 0].set_title(f'{price_column} Price Over Time')
            axes[0, 0].set_ylabel('Price')
            axes[0, 0].grid(True)
            
            # Returns distribution
            axes[0, 1].hist(returns * 100, bins=50, alpha=0.7)
            axes[0, 1].set_title('Returns Distribution')
            axes[0, 1].set_xlabel('Returns (%)')
            axes[0, 1].grid(True)
            
            # Cumulative returns
            axes[1, 0].plot(cumulative_returns.index, (cumulative_returns - 1) * 100)
            axes[1, 0].set_title('Cumulative Returns')
            axes[1, 0].set_ylabel('Cumulative Return (%)')
            axes[1, 0].grid(True)
            
            # Drawdown
            axes[1, 1].fill_between(drawdown.index, drawdown * 100, 0, alpha=0.7, color='red')
            axes[1, 1].set_title('Drawdown')
            axes[1, 1].set_ylabel('Drawdown (%)')
            axes[1, 1].grid(True)
            
            plt.tight_layout()
            plot_path = output_path / f"financial_analysis_{price_column}_{Path(file_path).stem}.png"
            plt.savefig(plot_path, dpi=300, bbox_inches='tight')
            plt.close()
            plots_saved.append(str(plot_path))
        
        return {
            "success": True,
            "performance_metrics": performance_metrics,
            "drawdown_metrics": drawdown_metrics,
            "risk_metrics": risk_metrics,
            "volume_metrics": volume_metrics,
            "benchmark_metrics": benchmark_metrics,
            "price_column": price_column,
            "risk_free_rate": risk_free_rate,
            "plots_saved": plots_saved,
            "message": f"Financial analysis completed for {price_column} with Sharpe ratio: {performance_metrics['sharpe_ratio']:.2f}"
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "file_path": file_path,
            "price_column": price_column,
            "message": f"Failed financial analysis: {str(e)}"
        }


@_lc_tool
@log_tool_wrapper("data_preprocessing")
def data_preprocessing(
    file_path: str,
    operations: List[str],
    columns: Optional[List[str]] = None,
    output_filename: Optional[str] = None,
    output_dir: str = "data/analysis",
) -> Dict[str, Any]:
    """Preprocess data with operations like normalization, scaling, feature engineering. Args: file_path, operations, columns, output_filename, output_dir."""
    try:
        df = pd.read_csv(file_path, index_col=0, parse_dates=True)
        original_shape = df.shape
        
        # Select columns if specified
        if columns:
            missing_cols = [col for col in columns if col not in df.columns]
            if missing_cols:
                return {
                    "success": False,
                    "error": f"Missing columns: {missing_cols}",
                    "available_columns": list(df.columns),
                    "message": f"Columns {missing_cols} not found"
                }
            df = df[columns]
        
        preprocessing_log = []
        
        for operation in operations:
            if operation == "remove_duplicates":
                before_count = len(df)
                df = df.drop_duplicates()
                after_count = len(df)
                preprocessing_log.append(f"Removed {before_count - after_count} duplicate rows")
            
            elif operation == "handle_missing":
                missing_before = df.isnull().sum().sum()
                # Forward fill then backward fill
                df = df.fillna(method='ffill').fillna(method='bfill')
                missing_after = df.isnull().sum().sum()
                preprocessing_log.append(f"Filled {missing_before - missing_after} missing values")
            
            elif operation == "normalize":
                numeric_cols = df.select_dtypes(include=[np.number]).columns
                for col in numeric_cols:
                    df[col] = (df[col] - df[col].mean()) / df[col].std()
                preprocessing_log.append(f"Normalized {len(numeric_cols)} numeric columns")
            
            elif operation == "standardize":
                numeric_cols = df.select_dtypes(include=[np.number]).columns
                for col in numeric_cols:
                    df[col] = (df[col] - df[col].min()) / (df[col].max() - df[col].min())
                preprocessing_log.append(f"Standardized {len(numeric_cols)} numeric columns")
            
            elif operation == "log_transform":
                numeric_cols = df.select_dtypes(include=[np.number]).columns
                for col in numeric_cols:
                    if (df[col] > 0).all():
                        df[f"{col}_log"] = np.log(df[col])
                preprocessing_log.append(f"Log transformed positive numeric columns")
            
            elif operation == "create_returns":
                numeric_cols = df.select_dtypes(include=[np.number]).columns
                for col in numeric_cols:
                    df[f"{col}_return"] = df[col].pct_change()
                preprocessing_log.append(f"Created return columns for {len(numeric_cols)} numeric columns")
            
            elif operation == "create_moving_averages":
                numeric_cols = df.select_dtypes(include=[np.number]).columns
                for col in numeric_cols:
                    df[f"{col}_ma_7"] = df[col].rolling(window=7).mean()
                    df[f"{col}_ma_30"] = df[col].rolling(window=30).mean()
                preprocessing_log.append(f"Created moving averages for {len(numeric_cols)} numeric columns")
            
            elif operation == "remove_outliers":
                numeric_cols = df.select_dtypes(include=[np.number]).columns
                outliers_removed = 0
                for col in numeric_cols:
                    Q1 = df[col].quantile(0.25)
                    Q3 = df[col].quantile(0.75)
                    IQR = Q3 - Q1
                    lower_bound = Q1 - 1.5 * IQR
                    upper_bound = Q3 + 1.5 * IQR
                    before_count = len(df)
                    df = df[(df[col] >= lower_bound) & (df[col] <= upper_bound)]
                    outliers_removed += before_count - len(df)
                preprocessing_log.append(f"Removed {outliers_removed} outlier rows")
        
        # Save processed data if filename provided
        output_path = None
        if output_filename:
            output_path = Path(output_dir) / output_filename
            output_path.parent.mkdir(parents=True, exist_ok=True)
            df.to_csv(output_path)
        
        return {
            "success": True,
            "original_shape": original_shape,
            "processed_shape": df.shape,
            "operations_applied": operations,
            "preprocessing_log": preprocessing_log,
            "output_path": str(output_path) if output_path else None,
            "new_columns": [col for col in df.columns if col not in pd.read_csv(file_path, index_col=0).columns],
            "message": f"Preprocessing completed: {original_shape} -> {df.shape}, applied {len(operations)} operations"
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "file_path": file_path,
            "operations": operations,
            "message": f"Failed preprocessing: {str(e)}"
        }


@_lc_tool
@log_tool_wrapper("multi_dataset_comparison")
def multi_dataset_comparison(
    file_paths: List[str],
    comparison_columns: List[str],
    dataset_labels: Optional[List[str]] = None,
    save_plots: bool = True,
    output_dir: str = "data/analysis",
) -> Dict[str, Any]:
    """Compare multiple datasets across specified columns. Args: file_paths, comparison_columns, dataset_labels, save_plots, output_dir."""
    try:
        if not dataset_labels:
            dataset_labels = [f"Dataset_{i+1}" for i in range(len(file_paths))]
        
        datasets = {}
        comparison_results = {}
        
        # Load all datasets
        for i, file_path in enumerate(file_paths):
            try:
                df = pd.read_csv(file_path, index_col=0, parse_dates=True)
                datasets[dataset_labels[i]] = df
            except Exception as e:
                return {
                    "success": False,
                    "error": f"Failed to load {file_path}: {str(e)}",
                    "message": f"Could not load dataset: {file_path}"
                }
        
        # Compare each column across datasets
        for col in comparison_columns:
            col_comparison = {}
            
            for label, df in datasets.items():
                if col in df.columns:
                    col_data = df[col].dropna()
                    col_comparison[label] = {
                        "count": len(col_data),
                        "mean": float(col_data.mean()),
                        "std": float(col_data.std()),
                        "min": float(col_data.min()),
                        "max": float(col_data.max()),
                        "median": float(col_data.median())
                    }
            
            # Calculate relative differences
            if len(col_comparison) > 1:
                means = [stats["mean"] for stats in col_comparison.values()]
                col_comparison["comparison_stats"] = {
                    "mean_of_means": float(np.mean(means)),
                    "std_of_means": float(np.std(means)),
                    "coefficient_of_variation": float(np.std(means) / np.mean(means)) if np.mean(means) != 0 else 0,
                    "range_of_means": float(max(means) - min(means))
                }
            
            comparison_results[col] = col_comparison
        
        # Save comparison plots if requested
        plots_saved = []
        if save_plots and comparison_results:
            output_path = Path(output_dir)
            output_path.mkdir(parents=True, exist_ok=True)
            
            n_cols = len(comparison_columns)
            fig, axes = plt.subplots(1, min(n_cols, 3), figsize=(5*min(n_cols, 3), 6))
            if n_cols == 1:
                axes = [axes]
            
            for i, col in enumerate(comparison_columns[:3]):  # Limit to 3 plots
                if col in comparison_results:
                    labels = list(comparison_results[col].keys())
                    labels = [l for l in labels if l != "comparison_stats"]
                    means = [comparison_results[col][label]["mean"] for label in labels]
                    
                    axes[i].bar(labels, means)
                    axes[i].set_title(f'{col} Comparison')
                    axes[i].set_ylabel('Mean Value')
                    axes[i].tick_params(axis='x', rotation=45)
            
            plt.tight_layout()
            plot_path = output_path / f"multi_dataset_comparison_{len(file_paths)}_datasets.png"
            plt.savefig(plot_path, dpi=300, bbox_inches='tight')
            plt.close()
            plots_saved.append(str(plot_path))
        
        return {
            "success": True,
            "comparison_results": comparison_results,
            "datasets_loaded": len(datasets),
            "dataset_labels": dataset_labels,
            "comparison_columns": comparison_columns,
            "plots_saved": plots_saved,
            "message": f"Compared {len(datasets)} datasets across {len(comparison_columns)} columns"
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "file_paths": file_paths,
            "message": f"Failed multi-dataset comparison: {str(e)}"
        }


@_lc_tool
@log_tool_wrapper("generate_investment_recommendations")
def generate_investment_recommendations(
    file_path: str,
    price_column: str = "price_tao_per_alpha",
    volume_column: Optional[str] = None,
    risk_tolerance: str = "moderate",
    min_liquidity_threshold: float = 1000.0,
    max_risk_score: float = 0.7,
    output_dir: str = "data/analysis",
) -> Dict[str, Any]:
    """Generate actionable investment recommendations with risk scoring. Args: file_path, price_column, volume_column, risk_tolerance, min_liquidity_threshold, max_risk_score, output_dir."""
    try:
        df = pd.read_csv(file_path, index_col=0, parse_dates=True)
        
        if price_column not in df.columns:
            return {
                "success": False,
                "error": f"Price column '{price_column}' not found",
                "available_columns": list(df.columns),
                "message": f"Column '{price_column}' does not exist"
            }
        
        # Group by subnet_id if available
        if 'subnet_id' in df.columns:
            grouped = df.groupby('subnet_id')
        else:
            # Treat entire dataset as one group
            grouped = [("all", df)]
            
        recommendations = []
        
        for subnet_id, subnet_data in grouped:
            if len(subnet_data) < 10:  # Skip subnets with insufficient data
                continue
                
            prices = subnet_data[price_column].dropna()
            returns = prices.pct_change().dropna()
            
            # Calculate key metrics
            total_return = (prices.iloc[-1] / prices.iloc[0] - 1) * 100
            volatility = returns.std() * np.sqrt(252) * 100
            sharpe_ratio = (returns.mean() * 252 - 0.02) / (returns.std() * np.sqrt(252))
            max_drawdown = ((prices.cumsum() / prices.cumsum().expanding().max() - 1).min()) * 100
            
            # Volume analysis if available
            liquidity_score = 1.0
            if volume_column and volume_column in subnet_data.columns:
                avg_volume = subnet_data[volume_column].mean()
                liquidity_score = min(avg_volume / min_liquidity_threshold, 1.0)
            
            # Risk scoring (0-1, where 1 is highest risk)
            risk_factors = {
                "volatility_risk": min(volatility / 100, 1.0),  # Cap at 100%
                "drawdown_risk": min(abs(max_drawdown) / 50, 1.0),  # Cap at 50%
                "liquidity_risk": 1.0 - liquidity_score,
                "return_consistency": min(abs(returns.std()) / abs(returns.mean()) if returns.mean() != 0 else 1.0, 1.0)
            }
            
            overall_risk_score = np.mean(list(risk_factors.values()))
            
            # Generate recommendation based on risk tolerance
            if risk_tolerance == "conservative":
                risk_threshold = 0.3
                min_sharpe = 0.5
            elif risk_tolerance == "moderate":
                risk_threshold = 0.6
                min_sharpe = 0.3
            else:  # aggressive
                risk_threshold = 0.8
                min_sharpe = 0.1
            
            # Decision logic
            if overall_risk_score <= risk_threshold and sharpe_ratio >= min_sharpe and total_return > 0:
                if total_return > 20 and sharpe_ratio > 1.0:
                    action = "STRONG_BUY"
                    confidence = 0.9
                elif total_return > 10 and sharpe_ratio > 0.5:
                    action = "BUY"
                    confidence = 0.7
                else:
                    action = "HOLD"
                    confidence = 0.6
            elif overall_risk_score > max_risk_score or total_return < -10:
                action = "SELL"
                confidence = 0.8
            else:
                action = "HOLD"
                confidence = 0.5
            
            recommendation = {
                "subnet_id": subnet_id,
                "action": action,
                "confidence": confidence,
                "metrics": {
                    "total_return_pct": round(total_return, 2),
                    "volatility_pct": round(volatility, 2),
                    "sharpe_ratio": round(sharpe_ratio, 3),
                    "max_drawdown_pct": round(max_drawdown, 2),
                    "liquidity_score": round(liquidity_score, 3)
                },
                "risk_analysis": {
                    "overall_risk_score": round(overall_risk_score, 3),
                    "risk_factors": {k: round(v, 3) for k, v in risk_factors.items()},
                    "risk_level": "LOW" if overall_risk_score < 0.3 else "MEDIUM" if overall_risk_score < 0.7 else "HIGH"
                },
                "reasoning": f"Action: {action} | Return: {total_return:.1f}% | Risk: {overall_risk_score:.2f} | Sharpe: {sharpe_ratio:.2f}"
            }
            
            recommendations.append(recommendation)
        
        # Sort by confidence and return
        recommendations.sort(key=lambda x: (x["confidence"], x["metrics"]["total_return_pct"]), reverse=True)
        
        # Summary statistics
        actions_summary = {}
        for rec in recommendations:
            action = rec["action"]
            actions_summary[action] = actions_summary.get(action, 0) + 1
        
        return {
            "success": True,
            "recommendations": recommendations,
            "summary": {
                "total_subnets_analyzed": len(recommendations),
                "actions_summary": actions_summary,
                "high_confidence_count": len([r for r in recommendations if r["confidence"] > 0.7]),
                "risk_tolerance": risk_tolerance,
                "avg_risk_score": round(np.mean([r["risk_analysis"]["overall_risk_score"] for r in recommendations]), 3)
            },
            "message": f"Generated {len(recommendations)} investment recommendations with {actions_summary.get('BUY', 0) + actions_summary.get('STRONG_BUY', 0)} buy signals"
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "file_path": file_path,
            "message": f"Failed to generate recommendations: {str(e)}"
        }


@_lc_tool
@log_tool_wrapper("performance_ranking")
def performance_ranking(
    file_path: str,
    ranking_criteria: List[str] = ["total_return", "sharpe_ratio", "risk_adjusted_return"],
    group_column: str = "subnet_id",
    price_column: str = "price_tao_per_alpha",
    save_report: bool = True,
    output_dir: str = "data/analysis",
) -> Dict[str, Any]:
    """Rank subnets/groups by performance criteria for decision making. Args: file_path, ranking_criteria, group_column, price_column, save_report, output_dir."""
    try:
        df = pd.read_csv(file_path, index_col=0, parse_dates=True)
        
        if group_column not in df.columns or price_column not in df.columns:
            return {
                "success": False,
                "error": f"Required columns missing: {group_column}, {price_column}",
                "available_columns": list(df.columns),
                "message": "Missing required columns for ranking"
            }
        
        grouped = df.groupby(group_column)
        rankings = []
        
        for group_id, group_data in grouped:
            if len(group_data) < 5:  # Skip groups with insufficient data
                continue
                
            prices = group_data[price_column].dropna()
            returns = prices.pct_change().dropna()
            
            if len(returns) == 0:
                continue
            
            # Calculate performance metrics
            metrics = {
                "group_id": group_id,
                "total_return": (prices.iloc[-1] / prices.iloc[0] - 1) * 100,
                "annualized_return": returns.mean() * 252 * 100,
                "volatility": returns.std() * np.sqrt(252) * 100,
                "sharpe_ratio": (returns.mean() * 252 - 0.02) / (returns.std() * np.sqrt(252)),
                "max_drawdown": ((prices.cumsum() / prices.cumsum().expanding().max() - 1).min()) * 100,
                "win_rate": (returns > 0).mean() * 100,
                "data_points": len(group_data)
            }
            
            # Calculate risk-adjusted return
            metrics["risk_adjusted_return"] = metrics["total_return"] / max(metrics["volatility"], 1.0)
            
            rankings.append(metrics)
        
        # Create rankings for each criterion
        ranking_results = {}
        
        for criterion in ranking_criteria:
            if criterion in ["total_return", "annualized_return", "sharpe_ratio", "risk_adjusted_return", "win_rate"]:
                # Higher is better
                sorted_rankings = sorted(rankings, key=lambda x: x.get(criterion, -float('inf')), reverse=True)
            elif criterion in ["volatility", "max_drawdown"]:
                # Lower is better (for volatility and drawdown)
                sorted_rankings = sorted(rankings, key=lambda x: abs(x.get(criterion, float('inf'))))
            else:
                continue
            
            # Add rank positions
            for i, item in enumerate(sorted_rankings):
                item[f"{criterion}_rank"] = i + 1
            
            ranking_results[criterion] = {
                "rankings": sorted_rankings[:10],  # Top 10
                "best_performer": sorted_rankings[0] if sorted_rankings else None,
                "worst_performer": sorted_rankings[-1] if sorted_rankings else None
            }
        
        # Calculate composite score (weighted average of ranks)
        weights = {
            "total_return": 0.3,
            "sharpe_ratio": 0.3,
            "risk_adjusted_return": 0.2,
            "volatility": -0.1,  # Negative weight (lower is better)
            "max_drawdown": -0.1  # Negative weight (lower is better)
        }
        
        for item in rankings:
            composite_score = 0
            weight_sum = 0
            for criterion, weight in weights.items():
                if f"{criterion}_rank" in item:
                    # Convert rank to score (lower rank = higher score)
                    rank_score = 1.0 / item[f"{criterion}_rank"]
                    composite_score += weight * rank_score
                    weight_sum += abs(weight)
            
            item["composite_score"] = composite_score / weight_sum if weight_sum > 0 else 0
        
        # Final composite ranking
        final_rankings = sorted(rankings, key=lambda x: x["composite_score"], reverse=True)
        
        # Save report if requested
        report_path = None
        if save_report:
            output_path = Path(output_dir)
            output_path.mkdir(parents=True, exist_ok=True)
            
            report_df = pd.DataFrame(final_rankings)
            report_path = output_path / f"performance_ranking_{Path(file_path).stem}.csv"
            report_df.to_csv(report_path, index=False)
        
        return {
            "success": True,
            "rankings": final_rankings,
            "ranking_criteria": ranking_criteria,
            "top_performers": final_rankings[:5],
            "bottom_performers": final_rankings[-3:],
            "total_groups_ranked": len(final_rankings),
            "report_path": str(report_path) if report_path else None,
            "message": f"Ranked {len(final_rankings)} groups by {len(ranking_criteria)} criteria"
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "file_path": file_path,
            "message": f"Failed performance ranking: {str(e)}"
        }


@_lc_tool
@log_tool_wrapper("discover_available_files")
def discover_available_files(
    base_dir: str = "data",
    file_extensions: List[str] = [".csv"],
    include_subdirs: bool = True,
) -> Dict[str, Any]:
    """Discover available data files under a base directory.

    Args:
        base_dir: Root folder to scan (default: 'data').
        file_extensions: File extensions to include (e.g., ['.csv']).
        include_subdirs: Whether to scan subfolders.

    Returns relative and full paths suitable for downstream tools.
    """
    try:
        base_path = Path(base_dir)
        if not base_path.exists():
            return {
                "success": False,
                "error": f"Directory '{base_dir}' does not exist",
                "message": f"Base directory '{base_dir}' not found"
            }
        
        discovered_files = {}
        total_files = 0
        
        # Discover files by subdirectory
        if include_subdirs:
            for subdir in base_path.iterdir():
                if subdir.is_dir():
                    subdir_files = []
                    for ext in file_extensions:
                        files = list(subdir.glob(f"*{ext}"))
                        for file_path in files:
                            try:
                                relative_path = str(file_path.relative_to(Path.cwd()))
                            except ValueError:
                                # Handle case where file_path is not relative to cwd
                                relative_path = str(file_path)
                            
                            file_info = {
                                "filename": file_path.name,
                                "full_path": str(file_path),
                                "relative_path": relative_path,
                                "size_mb": round(file_path.stat().st_size / (1024**2), 2),
                                "modified": file_path.stat().st_mtime
                            }
                            subdir_files.append(file_info)
                    
                    if subdir_files:
                        discovered_files[subdir.name] = subdir_files
                        total_files += len(subdir_files)
        
        # Also check base directory for files
        base_files = []
        for ext in file_extensions:
            files = list(base_path.glob(f"*{ext}"))
            for file_path in files:
                try:
                    relative_path = str(file_path.relative_to(Path.cwd()))
                except ValueError:
                    # Handle case where file_path is not relative to cwd
                    relative_path = str(file_path)
                
                file_info = {
                    "filename": file_path.name,
                    "full_path": str(file_path),
                    "relative_path": relative_path,
                    "size_mb": round(file_path.stat().st_size / (1024**2), 2),
                    "modified": file_path.stat().st_mtime
                }
                base_files.append(file_info)
        
        if base_files:
            discovered_files["root"] = base_files
            total_files += len(base_files)
        
        # Create summary by file type
        file_summary = {}
        for subdir, files in discovered_files.items():
            for file_info in files:
                ext = Path(file_info["filename"]).suffix
                if ext not in file_summary:
                    file_summary[ext] = []
                file_summary[ext].append({
                    "location": subdir,
                    "filename": file_info["filename"],
                    "relative_path": file_info["relative_path"]
                })
        
        return {
            "success": True,
            "discovered_files": discovered_files,
            "file_summary": file_summary,
            "total_files": total_files,
            "directories_scanned": list(discovered_files.keys()),
            "base_directory": base_dir,
            "message": f"Discovered {total_files} files across {len(discovered_files)} directories"
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "base_dir": base_dir,
            "message": f"Failed to discover files: {str(e)}"
        }


@_lc_tool
@log_tool_wrapper("smart_file_selector")
def smart_file_selector(
    query: str,
    base_dir: str = "data",
    file_type: str = "csv",
) -> Dict[str, Any]:
    """Select files by natural-language query over discovered files.

    Args:
        query: Description like 'combined subnets' or 'portfolio snapshot'.
        base_dir: Root data folder (default: 'data').
        file_type: File extension to filter (default: 'csv').

    Use with load_csv_data(file_path=...) after selecting.
    """
    try:
        # First discover all available files
        discovery_result = discover_available_files(base_dir=base_dir, file_extensions=[f".{file_type}"])
        
        if not discovery_result["success"]:
            return discovery_result
        
        discovered_files = discovery_result["discovered_files"]
        query_lower = query.lower()
        
        # Smart matching logic
        matched_files = []
        
        for subdir, files in discovered_files.items():
            for file_info in files:
                filename_lower = file_info["filename"].lower()
                score = 0
                
                # Exact matches get highest score
                if query_lower in filename_lower:
                    score += 10
                
                # Keyword matching
                query_words = query_lower.split()
                for word in query_words:
                    if word in filename_lower:
                        score += 5
                    if word in subdir.lower():
                        score += 3
                
                # Special patterns
                if "combined" in query_lower and "combined" in filename_lower:
                    score += 15
                if "subnet" in query_lower and "subnet" in filename_lower:
                    score += 10
                if "analysis" in query_lower and subdir == "analysis":
                    score += 8
                
                # Prefer more recent files (small bonus)
                if score > 0:
                    score += 1
                
                if score > 0:
                    matched_files.append({
                        **file_info,
                        "location": subdir,
                        "match_score": score,
                        "match_reason": f"Matched query '{query}' with score {score}"
                    })
        
        # Sort by match score
        matched_files.sort(key=lambda x: x["match_score"], reverse=True)
        
        # Provide recommendations
        recommendations = {
            "best_match": matched_files[0] if matched_files else None,
            "top_3_matches": matched_files[:3],
            "all_matches": matched_files
        }
        
        return {
            "success": True,
            "query": query,
            "recommendations": recommendations,
            "total_matches": len(matched_files),
            "available_files_count": discovery_result["total_files"],
            "message": f"Found {len(matched_files)} files matching '{query}'" + 
                      (f", best match: {matched_files[0]['relative_path']}" if matched_files else "")
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "query": query,
            "message": f"Failed to select files for query '{query}': {str(e)}"
        }
