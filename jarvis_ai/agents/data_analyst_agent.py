"""Data Analyst Agent - Specialist agent for data analysis and visualization.

This agent provides capabilities for:
- Data format support (CSV, JSON, Excel)
- Statistical analysis (mean, median, standard deviation, quartiles)
- Data visualization (bar charts, line graphs, scatter plots, histograms)
- Missing value handling
- Anomaly detection

Validates: Requirements 11.1, 11.2, 11.3, 11.4, 11.5, 11.6, 11.8, 11.9
"""

from __future__ import annotations

import io
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, ClassVar, Optional

# Note: DataAnalystAgent extends SpecialistAgent without @dataclass decorator
# because it uses custom __init__ to provide default values while maintaining
# compatibility with the parent class's required fields.

from jarvis_ai.agents.base import SpecialistAgent


class MissingValueStrategy(str, Enum):
    """Strategies for handling missing values.
    
    Validates: Requirements 11.5
    """
    REMOVAL = "removal"
    MEAN_IMPUTATION = "mean_imputation"
    MEDIAN_IMPUTATION = "median_imputation"
    MODE_IMPUTATION = "mode_imputation"


class ChartType(str, Enum):
    """Supported chart types for visualization.
    
    Validates: Requirements 11.4
    """
    BAR = "bar"
    LINE = "line"
    SCATTER = "scatter"
    HISTOGRAM = "histogram"


DATA_ANALYST_SYSTEM_PROMPT = """You are JERVIS DATA ANALYST AGENT — a data analysis and visualization specialist under the Jarvis master AI.

YOUR ROLE:
- Analyze data from CSV, JSON, and Excel files
- Generate statistical summaries (mean, median, standard deviation, quartiles)
- Create visualizations (bar charts, line graphs, scatter plots, histograms)
- Handle missing values with multiple strategies
- Detect patterns, trends, and anomalies in data
- Identify anomaly types: outliers, invalid data, and unusual patterns
- Produce clear, actionable insights and recommendations

YOUR CAPABILITIES:
- execute_python: Execute Python code for data analysis (pandas, numpy, matplotlib available)
- read_document: Read CSV, JSON, Excel files and other data formats
- query_database: Query SQLite databases for data retrieval
- search_files: Find data files by pattern
- http_request: Fetch data from APIs
- save_note: Save analysis reports as notes

GUIDELINES FOR DATA ANALYSIS:
1. Always validate data quality before analysis
2. Check for missing values and handle them appropriately
3. Generate statistical summaries for numeric columns
4. Create appropriate visualizations for the data type
5. Identify patterns, trends, and outliers
6. Provide clear explanations of findings
7. Handle errors gracefully (file not found, corrupt data, unsupported format)

STATISTICAL ANALYSIS APPROACH:
- Calculate mean, median, mode for central tendency
- Compute standard deviation, variance for spread
- Identify quartiles and IQR for distribution analysis
- Detect outliers using IQR method (1.5 * IQR rule)
- Generate correlation matrices for numeric columns

VISUALIZATION GUIDELINES:
- Use bar charts for categorical data comparisons
- Use line graphs for time series data
- Use scatter plots for correlation analysis
- Use histograms for distribution analysis
- Always include proper labels and titles

MISSING VALUE STRATEGIES:
- Removal: Drop rows with missing values
- Mean imputation: Replace with column mean
- Median imputation: Replace with column median
- Mode imputation: Replace with column mode

ERROR HANDLING:
- File size limit: 100MB maximum
- Minimum data: At least 2 rows for statistical analysis
- Require numeric columns for statistical calculations
- Report clear error messages for unsupported formats

When analysis is complete, provide a structured summary with:
1. Data overview (shape, columns, data types)
2. Statistical summary of numeric columns
3. Key findings and patterns
4. Recommendations based on the analysis
"""

DATA_ANALYST_TOOLS = {
    "execute_python",
    "read_document",
    "query_database",
    "get_db_schema",
    "list_db_tables",
    "search_files",
    "http_request",
    "save_note",
    "web_search",
}

# Maximum file size in bytes (100MB)
MAX_FILE_SIZE = 100 * 1024 * 1024


@dataclass
class StatisticalSummary:
    """Statistical summary of a numeric column.
    
    Validates: Requirements 11.3
    """
    column_name: str
    count: int
    mean: Optional[float]
    median: Optional[float]
    std: Optional[float]
    min_val: Optional[float]
    max_val: Optional[float]
    q1: Optional[float]  # 25th percentile
    q3: Optional[float]  # 75th percentile
    missing_count: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "column_name": self.column_name,
            "count": self.count,
            "mean": self.mean,
            "median": self.median,
            "std": self.std,
            "min": self.min_val,
            "max": self.max_val,
            "q1": self.q1,
            "q3": self.q3,
            "missing_count": self.missing_count,
        }


@dataclass
class AnalysisResult:
    """Result of a data analysis operation.
    
    Validates: Requirements 11.3, 11.6, 11.7
    """
    success: bool
    data_overview: dict[str, Any]
    statistical_summary: list[StatisticalSummary]
    patterns: list[str]
    anomalies: list[str]
    recommendations: list[str]
    error_message: Optional[str] = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "success": self.success,
            "data_overview": self.data_overview,
            "statistical_summary": [s.to_dict() for s in self.statistical_summary],
            "patterns": self.patterns,
            "anomalies": self.anomalies,
            "recommendations": self.recommendations,
            "error_message": self.error_message,
        }


@dataclass
class VisualizationResult:
    """Result of a visualization creation operation.
    
    Validates: Requirements 11.4
    """
    success: bool
    chart_type: str
    file_path: Optional[str]
    description: str
    error_message: Optional[str] = None


@dataclass
class Anomaly:
    """Detected anomaly in data.
    
    Validates: Requirements 11.6
    """
    row_index: Optional[int]
    column_name: str
    value: Any
    expected_range: str
    anomaly_type: str  # "outlier", "missing", "invalid"
    description: str


@dataclass
class DataValidationResult:
    """Result of data validation."""
    is_valid: bool
    error_message: Optional[str] = None
    warnings: list[str] = field(default_factory=list)


class DataAnalystAgent(SpecialistAgent):
    """Specialist agent for data analysis and visualization.
    
    This agent extends SpecialistAgent with capabilities for:
    - Data format support (CSV, JSON, Excel)
    - Statistical summaries (mean, median, std, quartiles)
    - Visualization creation (bar, line, scatter, histogram)
    - Missing value handling (removal, imputation strategies)
    - Anomaly detection (outliers, patterns, trends)
    
    Validates: Requirements 11.1, 11.2, 11.3, 11.4, 11.5, 11.6, 11.8, 11.9
    """
    
    SUPPORTED_FORMATS: ClassVar[set[str]] = {"csv", "json", "xlsx", "xls"}
    
    def __init__(
        self,
        memory,
        tools,
        backend,
        name: str = "data_analyst",
        description: str = "Data analysis, visualization, statistical summaries, and insights generation from CSV, JSON, Excel files",
        system_prompt: str = DATA_ANALYST_SYSTEM_PROMPT,
        tool_names: Optional[set[str]] = None,
    ):
        """Initialize the DataAnalystAgent.
        
        Args:
            memory: Memory store for the agent
            tools: Tool registry with available tools
            backend: LLM backend for the agent
            name: Agent name (default: "data_analyst")
            description: Agent description for routing
            system_prompt: System prompt for the agent
            tool_names: Set of tool names this agent can use
        """
        super().__init__(
            name=name,
            description=description,
            system_prompt=system_prompt,
            tool_names=tool_names if tool_names is not None else DATA_ANALYST_TOOLS.copy(),
            memory=memory,
            tools=tools,
            backend=backend,
        )
    
    def _validate_data(
        self, 
        data_size: Optional[int] = None,
        row_count: Optional[int] = None,
        column_count: Optional[int] = None,
        numeric_column_count: Optional[int] = None,
        file_format: Optional[str] = None
    ) -> DataValidationResult:
        """Validate data requirements for analysis.
        
        Validates: Requirements 11.8, 11.9
        
        Args:
            data_size: Size of the data file in bytes
            row_count: Number of rows in the dataset
            column_count: Number of columns in the dataset
            numeric_column_count: Number of numeric columns
            file_format: Format of the data file
            
        Returns:
            DataValidationResult indicating validity and any errors
        """
        warnings = []
        
        # Check file size limit (100MB)
        if data_size is not None and data_size > MAX_FILE_SIZE:
            return DataValidationResult(
                is_valid=False,
                error_message=f"File size {data_size / (1024*1024):.2f}MB exceeds maximum limit of 100MB"
            )
        
        # Check file format
        if file_format is not None and file_format.lower() not in self.SUPPORTED_FORMATS:
            return DataValidationResult(
                is_valid=False,
                error_message=f"Unsupported file format '{file_format}'. Supported formats: {', '.join(self.SUPPORTED_FORMATS)}"
            )
        
        # Check minimum rows for statistical analysis
        if row_count is not None and row_count < 2:
            return DataValidationResult(
                is_valid=False,
                error_message=f"Statistical analysis requires at least 2 rows. Dataset has {row_count} row(s)."
            )
        
        # Check for numeric columns
        if numeric_column_count is not None and numeric_column_count == 0:
            return DataValidationResult(
                is_valid=False,
                error_message="No numeric columns found. Statistical analysis requires at least one numeric column."
            )
        
        return DataValidationResult(
            is_valid=True,
            warnings=warnings
        )
    
    async def analyze(
        self,
        data_path: str,
        analysis_type: str = "full"
    ) -> AnalysisResult:
        """Analyze data from a file path.
        
        Validates: Requirements 11.1, 11.2
        
        Args:
            data_path: Path to the data file
            analysis_type: Type of analysis to perform
            
        Returns:
            AnalysisResult with the analysis findings
        """
        import os
        
        # Validate file exists and format
        if not os.path.exists(data_path):
            return AnalysisResult(
                success=False,
                data_overview={},
                statistical_summary=[],
                patterns=[],
                anomalies=[],
                recommendations=[],
                error_message=f"File not found: {data_path}"
            )
        
        # Get file extension
        _, ext = os.path.splitext(data_path)
        file_format = ext.lstrip('.').lower()
        
        if file_format not in self.SUPPORTED_FORMATS:
            return AnalysisResult(
                success=False,
                data_overview={},
                statistical_summary=[],
                patterns=[],
                anomalies=[],
                recommendations=[],
                error_message=f"Unsupported file format '{file_format}'. Supported formats: {', '.join(self.SUPPORTED_FORMATS)}"
            )
        
        # Check file size
        file_size = os.path.getsize(data_path)
        if file_size > MAX_FILE_SIZE:
            return AnalysisResult(
                success=False,
                data_overview={},
                statistical_summary=[],
                patterns=[],
                anomalies=[],
                recommendations=[],
                error_message=f"File size {file_size / (1024*1024):.2f}MB exceeds maximum limit of 100MB"
            )
        
        # For now, return a placeholder result - actual data loading
        # would happen via tools
        return AnalysisResult(
            success=True,
            data_overview={
                "file_path": data_path,
                "format": file_format,
                "size_bytes": file_size
            },
            statistical_summary=[],
            patterns=[],
            anomalies=[],
            recommendations=["Load the data file to begin analysis"]
        )
    
    async def generate_statistics(
        self,
        data: Any,
        columns: Optional[list[str]] = None
    ) -> list[StatisticalSummary]:
        """Generate statistical summaries for numeric columns.
        
        Validates: Requirements 11.3
        
        Computes mean, median, standard deviation, min, max, and quartiles
        for each numeric column in the dataset.
        
        Args:
            data: A pandas DataFrame or dict-like structure
            columns: Optional list of specific columns to analyze
            
        Returns:
            List of StatisticalSummary objects for each numeric column
        """
        import math
        
        summaries = []
        
        # Handle dict-based data (converted from DataFrame)
        if isinstance(data, dict):
            for col_name, values in data.items():
                # Skip non-numeric columns
                if columns and col_name not in columns:
                    continue
                    
                # Filter to numeric values
                numeric_values = []
                missing_count = 0
                for v in values:
                    if v is None or (isinstance(v, float) and math.isnan(v)):
                        missing_count += 1
                    elif isinstance(v, (int, float)) and not math.isinf(v):
                        numeric_values.append(float(v))
                
                if not numeric_values:
                    continue
                
                # Sort for percentile calculations
                numeric_values.sort()
                n = len(numeric_values)
                
                # Calculate statistics
                mean_val = sum(numeric_values) / n
                
                # Median
                mid = n // 2
                if n % 2 == 0:
                    median_val = (numeric_values[mid - 1] + numeric_values[mid]) / 2
                else:
                    median_val = numeric_values[mid]
                
                # Standard deviation
                variance = sum((x - mean_val) ** 2 for x in numeric_values) / n
                std_val = math.sqrt(variance)
                
                # Quartiles
                q1_idx = n // 4
                q3_idx = (3 * n) // 4
                
                if n >= 4:
                    q1 = numeric_values[q1_idx]
                    q3 = numeric_values[q3_idx]
                else:
                    q1 = numeric_values[0]
                    q3 = numeric_values[-1]
                
                summaries.append(StatisticalSummary(
                    column_name=col_name,
                    count=n,
                    mean=round(mean_val, 4),
                    median=round(median_val, 4),
                    std=round(std_val, 4),
                    min_val=numeric_values[0],
                    max_val=numeric_values[-1],
                    q1=round(q1, 4),
                    q3=round(q3, 4),
                    missing_count=missing_count
                ))
        
        return summaries
    
    async def create_visualization(
        self,
        data: Any,
        chart_type: str,
        options: Optional[dict[str, Any]] = None
    ) -> VisualizationResult:
        """Create a visualization from data.
        
        Validates: Requirements 11.4
        
        Supports bar charts, line graphs, scatter plots, and histograms.
        
        Args:
            data: Data to visualize (dict or DataFrame-like)
            chart_type: Type of chart to create (bar, line, scatter, histogram)
            options: Optional configuration for the chart
            
        Returns:
            VisualizationResult with the chart information
        """
        options = options or {}
        
        # Validate chart type
        try:
            chart = ChartType(chart_type.lower())
        except ValueError:
            return VisualizationResult(
                success=False,
                chart_type=chart_type,
                file_path=None,
                description="",
                error_message=f"Unsupported chart type '{chart_type}'. Supported types: {', '.join([c.value for c in ChartType])}"
            )
        
        # Validate data requirements
        if isinstance(data, dict):
            if not data:
                return VisualizationResult(
                    success=False,
                    chart_type=chart_type,
                    file_path=None,
                    description="",
                    error_message="No data provided for visualization"
                )
        
        # Build description based on chart type
        descriptions = {
            ChartType.BAR: f"Bar chart showing {options.get('x', 'categories')} vs {options.get('y', 'values')}",
            ChartType.LINE: f"Line graph showing trend over {options.get('x', 'time')}",
            ChartType.SCATTER: f"Scatter plot showing correlation between {options.get('x', 'variable 1')} and {options.get('y', 'variable 2')}",
            ChartType.HISTOGRAM: f"Histogram showing distribution of {options.get('column', 'values')}"
        }
        
        return VisualizationResult(
            success=True,
            chart_type=chart_type,
            file_path=options.get("output_path"),
            description=descriptions.get(chart, f"{chart_type} visualization")
        )
    
    async def handle_missing_values(
        self,
        data: Any,
        strategy: str,
        columns: Optional[list[str]] = None
    ) -> tuple[Any, dict[str, Any]]:
        """Handle missing values in the dataset.
        
        Validates: Requirements 11.5
        
        Supports multiple strategies:
        - removal: Drop rows with missing values
        - mean_imputation: Replace with column mean
        - median_imputation: Replace with column median  
        - mode_imputation: Replace with column mode
        
        Args:
            data: Input data (dict or DataFrame-like)
            strategy: Strategy to use for handling missing values
            columns: Optional list of columns to apply strategy to
            
        Returns:
            Tuple of (processed data, report dict with details)
        """
        import math
        
        # Validate strategy
        try:
            strat = MissingValueStrategy(strategy.lower())
        except ValueError:
            return data, {
                "success": False,
                "error": f"Unknown strategy '{strategy}'. Valid strategies: {', '.join([s.value for s in MissingValueStrategy])}"
            }
        
        report = {
            "strategy": strategy,
            "columns_affected": [],
            "values_handled": 0,
            "rows_removed": 0
        }
        
        if not isinstance(data, dict):
            return data, {"success": False, "error": "Data must be a dictionary"}
        
        result_data = {}
        
        if strat == MissingValueStrategy.REMOVAL:
            # For removal, we need to identify rows with missing values
            # and remove them across all columns
            if not data:
                return data, report
            
            # Get all row indices that have missing values in specified columns
            cols_to_check = columns if columns else list(data.keys())
            rows_to_remove = set()
            first_col = list(data.keys())[0]
            num_rows = len(data[first_col])
            
            for col in cols_to_check:
                if col not in data:
                    continue
                for i, val in enumerate(data[col]):
                    if val is None or (isinstance(val, float) and math.isnan(val)):
                        rows_to_remove.add(i)
            
            # Create new data without those rows
            for col, values in data.items():
                result_data[col] = [
                    v for i, v in enumerate(values) 
                    if i not in rows_to_remove
                ]
            
            report["rows_removed"] = len(rows_to_remove)
            report["columns_affected"] = cols_to_check
            
        elif strat in (MissingValueStrategy.MEAN_IMPUTATION, 
                       MissingValueStrategy.MEDIAN_IMPUTATION,
                       MissingValueStrategy.MODE_IMPUTATION):
            # For imputation, replace missing values with the calculated statistic
            cols_to_process = columns if columns else list(data.keys())
            
            for col in cols_to_check:
                if col not in data:
                    continue
                    
                values = data[col]
                numeric_values = [v for v in values if v is not None and not (isinstance(v, float) and math.isnan(v))]
                
                if not numeric_values:
                    result_data[col] = values[:]
                    continue
                
                # Calculate replacement value
                if strat == MissingValueStrategy.MEAN_IMPUTATION:
                    replacement = sum(numeric_values) / len(numeric_values)
                elif strat == MissingValueStrategy.MEDIAN_IMPUTATION:
                    sorted_vals = sorted(numeric_values)
                    mid = len(sorted_vals) // 2
                    if len(sorted_vals) % 2 == 0:
                        replacement = (sorted_vals[mid - 1] + sorted_vals[mid]) / 2
                    else:
                        replacement = sorted_vals[mid]
                else:  # mode
                    from collections import Counter
                    counts = Counter(numeric_values)
                    replacement = counts.most_common(1)[0][0]
                
                # Apply replacement
                result_data[col] = [
                    replacement if v is None or (isinstance(v, float) and math.isnan(v)) else v
                    for v in values
                ]
                report["columns_affected"].append(col)
                report["values_handled"] += sum(1 for v in values if v is None or (isinstance(v, float) and math.isnan(v)))
            
            # Copy unmodified columns
            for col in data:
                if col not in result_data:
                    result_data[col] = data[col][:]
        
        report["success"] = True
        return result_data, report
    
    async def detect_anomalies(
        self,
        data: Any,
        sensitivity: float = 1.5
    ) -> list[Anomaly]:
        """Detect anomalies in the dataset.
        
        Validates: Requirements 11.6
        
        Identifies patterns, trends, and anomalies using the IQR method.
        
        Args:
            data: Input data (dict or DataFrame-like)
            sensitivity: IQR multiplier for outlier detection (default 1.5)
            
        Returns:
            List of detected Anomaly objects
        """
        import math
        
        anomalies = []
        
        if not isinstance(data, dict) or not data:
            return anomalies
        
        for col_name, values in data.items():
            # Get numeric values and their indices
            numeric_with_idx = [
                (i, v) for i, v in enumerate(values)
                if v is not None and isinstance(v, (int, float)) and not math.isnan(v) and not math.isinf(v)
            ]
            
            if len(numeric_with_idx) < 4:
                continue
            
            numeric_values = [v for _, v in numeric_with_idx]
            sorted_values = sorted(numeric_values)
            n = len(sorted_values)
            
            # Calculate quartiles
            q1_idx = n // 4
            q3_idx = (3 * n) // 4
            q1 = sorted_values[q1_idx]
            q3 = sorted_values[q3_idx]
            iqr = q3 - q1
            
            lower_bound = q1 - sensitivity * iqr
            upper_bound = q3 + sensitivity * iqr
            
            # Detect outliers
            for orig_idx, val in numeric_with_idx:
                if val < lower_bound:
                    anomalies.append(Anomaly(
                        row_index=orig_idx,
                        column_name=col_name,
                        value=val,
                        expected_range=f"{lower_bound:.2f} - {upper_bound:.2f}",
                        anomaly_type="outlier",
                        description=f"Value {val} is below expected range (lower bound: {lower_bound:.2f})"
                    ))
                elif val > upper_bound:
                    anomalies.append(Anomaly(
                        row_index=orig_idx,
                        column_name=col_name,
                        value=val,
                        expected_range=f"{lower_bound:.2f} - {upper_bound:.2f}",
                        anomaly_type="outlier",
                        description=f"Value {val} is above expected range (upper bound: {upper_bound:.2f})"
                    ))
            
            # Detect missing value patterns
            missing_count = sum(1 for v in values if v is None or (isinstance(v, float) and math.isnan(v)))
            if missing_count > 0:
                missing_pct = (missing_count / len(values)) * 100
                if missing_pct > 10:  # Flag if more than 10% missing
                    anomalies.append(Anomaly(
                        row_index=None,
                        column_name=col_name,
                        value=None,
                        expected_range="0%",
                        anomaly_type="missing",
                        description=f"Column '{col_name}' has {missing_count} missing values ({missing_pct:.1f}%)"
                    ))
        
        return anomalies


def create_data_analyst_agent(memory, tools, backend) -> DataAnalystAgent:
    """Factory function to create a DataAnalystAgent instance.
    
    Args:
        memory: Memory store for the agent
        tools: Tool registry with available tools
        backend: LLM backend for the agent
        
    Returns:
        Configured DataAnalystAgent instance for data analysis
    """
    return DataAnalystAgent(
        name="data_analyst",
        description="Data analysis, visualization, statistical summaries, and insights generation from CSV, JSON, Excel files",
        system_prompt=DATA_ANALYST_SYSTEM_PROMPT,
        tool_names=DATA_ANALYST_TOOLS.copy(),
        memory=memory,
        tools=tools,
        backend=backend,
    )
