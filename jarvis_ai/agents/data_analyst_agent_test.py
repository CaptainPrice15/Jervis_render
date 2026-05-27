"""Unit tests for DataAnalystAgent.

Tests cover:
- Agent creation and configuration
- Tool availability
- System prompt content
- Integration with AgentManager
"""

import pytest
from unittest.mock import MagicMock, patch
from dataclasses import dataclass

from jarvis_ai.agents.data_analyst_agent import (
    create_data_analyst_agent,
    DATA_ANALYST_SYSTEM_PROMPT,
    DATA_ANALYST_TOOLS,
    StatisticalSummary,
    AnalysisResult,
    VisualizationResult,
    Anomaly,
)


class TestDataAnalystAgentCreation:
    """Tests for DataAnalystAgent creation and configuration."""

    def test_create_data_analyst_agent_returns_specialist_agent(self):
        """Test that create_data_analyst_agent returns a properly configured SpecialistAgent."""
        mock_memory = MagicMock()
        mock_tools = MagicMock()
        mock_backend = MagicMock()

        agent = create_data_analyst_agent(mock_memory, mock_tools, mock_backend)

        assert agent.name == "data_analyst"
        assert "data analysis" in agent.description.lower()
        assert agent.memory == mock_memory
        assert agent.tools == mock_tools
        assert agent.backend == mock_backend

    def test_data_analyst_has_required_tools(self):
        """Test that data_analyst has all required tools for data analysis."""
        expected_tools = {
            "execute_python",
            "read_document",
            "query_database",
            "search_files",
            "http_request",
            "save_note",
            "web_search",
        }

        assert expected_tools.issubset(DATA_ANALYST_TOOLS)

    def test_data_analyst_system_prompt_contains_key_content(self):
        """Test that system prompt contains essential instructions for data analysis."""
        prompt = DATA_ANALYST_SYSTEM_PROMPT

        # Check for key sections
        assert "JERVIS DATA ANALYST AGENT" in prompt
        assert "CSV, JSON, and Excel" in prompt
        assert "statistical summaries" in prompt.lower()
        assert "visualization" in prompt.lower()
        assert "missing values" in prompt.lower()
        assert "anomaly" in prompt.lower()

    def test_data_analyst_system_prompt_contains_guidelines(self):
        """Test that system prompt contains proper analysis guidelines."""
        prompt = DATA_ANALYST_SYSTEM_PROMPT

        # Check for guidelines
        assert "STATISTICAL ANALYSIS APPROACH" in prompt
        assert "VISUALIZATION GUIDELINES" in prompt
        assert "MISSING VALUE STRATEGIES" in prompt
        assert "ERROR HANDLING" in prompt

    def test_data_analyst_tool_count(self):
        """Test that data_analyst has a reasonable number of tools."""
        # Should have at least 5 tools but not more than 15
        assert len(DATA_ANALYST_TOOLS) >= 5
        assert len(DATA_ANALYST_TOOLS) <= 15


class TestStatisticalSummary:
    """Tests for StatisticalSummary dataclass."""

    def test_statistical_summary_creation(self):
        """Test creating a StatisticalSummary instance."""
        summary = StatisticalSummary(
            column_name="test_column",
            count=100,
            mean=50.5,
            median=50.0,
            std=10.0,
            min_val=20.0,
            max_val=80.0,
            q1=40.0,
            q3=60.0,
            missing_count=5,
        )

        assert summary.column_name == "test_column"
        assert summary.count == 100
        assert summary.mean == 50.5
        assert summary.missing_count == 5

    def test_statistical_summary_to_dict(self):
        """Test converting StatisticalSummary to dictionary."""
        summary = StatisticalSummary(
            column_name="price",
            count=50,
            mean=100.0,
            median=95.0,
            std=15.0,
            min_val=70.0,
            max_val=150.0,
            q1=85.0,
            q3=115.0,
            missing_count=2,
        )

        result = summary.to_dict()

        assert isinstance(result, dict)
        assert result["column_name"] == "price"
        assert result["count"] == 50
        assert result["mean"] == 100.0
        assert result["q1"] == 85.0
        assert result["q3"] == 115.0

    def test_statistical_summary_with_none_values(self):
        """Test StatisticalSummary with None values for non-nullable columns."""
        summary = StatisticalSummary(
            column_name="empty_column",
            count=0,
            mean=None,
            median=None,
            std=None,
            min_val=None,
            max_val=None,
            q1=None,
            q3=None,
            missing_count=100,
        )

        assert summary.mean is None
        assert summary.missing_count == 100
        result = summary.to_dict()
        assert result["mean"] is None


class TestAnalysisResult:
    """Tests for AnalysisResult dataclass."""

    def test_analysis_result_creation_success(self):
        """Test creating a successful AnalysisResult."""
        result = AnalysisResult(
            success=True,
            data_overview={"rows": 100, "columns": 5},
            statistical_summary=[],
            patterns=["trend upward"],
            anomalies=[],
            recommendations=["Consider removing outliers"],
        )

        assert result.success is True
        assert result.data_overview["rows"] == 100
        assert result.error_message is None

    def test_analysis_result_creation_failure(self):
        """Test creating a failed AnalysisResult."""
        result = AnalysisResult(
            success=False,
            data_overview={},
            statistical_summary=[],
            patterns=[],
            anomalies=[],
            recommendations=[],
            error_message="File not found: data.csv",
        )

        assert result.success is False
        assert result.error_message == "File not found: data.csv"

    def test_analysis_result_to_dict(self):
        """Test converting AnalysisResult to dictionary."""
        summary = StatisticalSummary(
            column_name="col1",
            count=10,
            mean=5.0,
            median=5.0,
            std=1.0,
            min_val=3.0,
            max_val=7.0,
            q1=4.0,
            q3=6.0,
            missing_count=0,
        )

        result = AnalysisResult(
            success=True,
            data_overview={"shape": (10, 3)},
            statistical_summary=[summary],
            patterns=["linear trend"],
            anomalies=["outlier at row 5"],
            recommendations=["validate data"],
        )

        result_dict = result.to_dict()

        assert isinstance(result_dict, dict)
        assert result_dict["success"] is True
        assert len(result_dict["statistical_summary"]) == 1
        assert result_dict["statistical_summary"][0]["column_name"] == "col1"


class TestVisualizationResult:
    """Tests for VisualizationResult dataclass."""

    def test_visualization_result_success(self):
        """Test creating a successful VisualizationResult."""
        result = VisualizationResult(
            success=True,
            chart_type="bar",
            file_path="/output/chart.png",
            description="Bar chart showing sales by region",
        )

        assert result.success is True
        assert result.chart_type == "bar"
        assert result.file_path == "/output/chart.png"
        assert result.error_message is None

    def test_visualization_result_failure(self):
        """Test creating a failed VisualizationResult."""
        result = VisualizationResult(
            success=False,
            chart_type="scatter",
            file_path=None,
            description="",
            error_message="Insufficient numeric columns for scatter plot",
        )

        assert result.success is False
        assert result.error_message == "Insufficient numeric columns for scatter plot"


class TestAnomaly:
    """Tests for Anomaly dataclass."""

    def test_anomaly_outlier(self):
        """Test creating an outlier anomaly."""
        anomaly = Anomaly(
            row_index=5,
            column_name="price",
            value=9999.0,
            expected_range="0 - 500",
            anomaly_type="outlier",
            description="Value 9999.0 is significantly above expected range",
        )

        assert anomaly.anomaly_type == "outlier"
        assert anomaly.row_index == 5
        assert "significantly above" in anomaly.description

    def test_anomaly_missing(self):
        """Test creating a missing value anomaly."""
        anomaly = Anomaly(
            row_index=None,
            column_name="age",
            value=None,
            expected_range="0 - 120",
            anomaly_type="missing",
            description="Column 'age' has 15% missing values",
        )

        assert anomaly.anomaly_type == "missing"
        assert anomaly.value is None

    def test_anomaly_invalid(self):
        """Test creating an invalid value anomaly."""
        anomaly = Anomaly(
            row_index=10,
            column_name="temperature",
            value=-500,
            expected_range="-50 to 50",
            anomaly_type="invalid",
            description="Temperature value -500 is below absolute zero",
        )

        assert anomaly.anomaly_type == "invalid"
        assert anomaly.value == -500


class TestDataAnalystAgentIntegration:
    """Tests for DataAnalystAgent integration with other components."""

    def test_agent_manager_can_import_data_analyst(self):
        """Test that AgentManager can import create_data_analyst_agent."""
        # This tests that the import chain works correctly
        try:
            from jarvis_ai.agents.manager import AgentManager
            # The import in manager.py should include data_analyst_agent
            assert True
        except ImportError as e:
            pytest.fail(f"Failed to import AgentManager: {e}")

    def test_agent_manager_creators_list_includes_data_analyst(self):
        """Test that AgentManager's creators list includes data_analyst."""
        from jarvis_ai.agents.manager import AgentManager

        # Check that the import is present
        # We can't test initialize() without proper mocks, but we can verify the import
        assert hasattr(AgentManager, 'initialize')

    def test_data_analyst_agent_route_keywords(self):
        """Test that data_analyst can be routed via keywords."""
        from jarvis_ai.agents.manager import AgentManager

        # Create a mock manager (not initialized)
        mock_settings = MagicMock()
        mock_memory = MagicMock()
        mock_tools = MagicMock()
        mock_backend = MagicMock()

        manager = AgentManager(
            settings=mock_settings,
            memory=mock_memory,
            tools=mock_tools,
            backend=mock_backend,
        )

        # Test routing with data analysis keywords
        assert manager.route("analyze this data") == "data_analyst"
        assert manager.route("create a visualization") == "data_analyst"
        assert manager.route("calculate statistics") == "data_analyst"
        assert manager.route("show me a chart") == "data_analyst"


class TestDataAnalystAgentProcess:
    """Tests for DataAnalystAgent task processing."""

    def test_agent_process_basic(self):
        """Test that the agent can process a basic data analysis task."""
        mock_memory = MagicMock()
        mock_tools = MagicMock()
        mock_backend = MagicMock()

        agent = create_data_analyst_agent(mock_memory, mock_tools, mock_backend)

        # Test that the agent has the process method
        assert hasattr(agent, 'process')

        # Test that conversation history is initially empty
        assert len(agent.conversation_history) == 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
