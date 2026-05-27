"""
Agent Performance Analytics Module.

This module provides performance metrics collection and analysis capabilities
for the agent orchestration system.

Requirements: 18.2
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any
import uuid


class MetricType(str, Enum):
    """
    Types of performance metrics for agent analytics.
    
    This enum defines the standard metric types that can be collected
    and analyzed by the AgentPerformanceAnalytics system.
    
    Attributes:
        EXECUTION_TIME: Time taken to execute a task (in milliseconds)
        TOKEN_USAGE: Number of tokens consumed during task execution
        ERROR_RATE: Rate of errors encountered during task execution
        USER_SATISFACTION: User satisfaction score (0.0 to 1.0)
        TASK_SUCCESS: Task completion success rate (0.0 to 1.0)
    
    Requirements: 18.2
    """
    
    EXECUTION_TIME = "execution_time"
    TOKEN_USAGE = "token_usage"
    ERROR_RATE = "error_rate"
    USER_SATISFACTION = "user_satisfaction"
    TASK_SUCCESS = "task_success"


@dataclass
class PerformanceMetric:
    """
    A single performance metric measurement for an agent.
    
    This dataclass represents an individual measurement of agent performance,
    tracking a specific metric type at a point in time with optional labels
    for filtering and aggregation.
    
    Attributes:
        metric_id: Unique identifier for this metric measurement
        metric_type: The type of metric being measured (from MetricType enum)
        agent_id: Identifier of the agent this metric belongs to
        value: The numeric value of the metric
        timestamp: When this metric was recorded
        labels: Optional key-value pairs for filtering and aggregation (e.g., task_type, environment)
    
    Requirements: 18.1
    """
    
    metric_id: str = field(default_factory=lambda: uuid.uuid4().hex[:16])
    metric_type: MetricType = MetricType.EXECUTION_TIME
    agent_id: str = ""
    value: float = 0.0
    timestamp: datetime = field(default_factory=datetime.now)
    labels: dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> dict[str, Any]:
        """
        Convert the metric to a dictionary representation.
        
        Returns:
            Dictionary containing all metric fields with serialized values
        """
        return {
            "metric_id": self.metric_id,
            "metric_type": self.metric_type.value if isinstance(self.metric_type, MetricType) else self.metric_type,
            "agent_id": self.agent_id,
            "value": self.value,
            "timestamp": self.timestamp.isoformat(),
            "labels": self.labels,
        }
    
    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "PerformanceMetric":
        """
        Create a PerformanceMetric from a dictionary representation.
        
        Args:
            data: Dictionary containing metric data
            
        Returns:
            PerformanceMetric instance
        """
        metric_type = data.get("metric_type", MetricType.EXECUTION_TIME)
        if isinstance(metric_type, str):
            metric_type = MetricType(metric_type)
        
        timestamp = data.get("timestamp")
        if isinstance(timestamp, str):
            timestamp = datetime.fromisoformat(timestamp)
        elif timestamp is None:
            timestamp = datetime.now()
        
        return cls(
            metric_id=data.get("metric_id", uuid.uuid4().hex[:16]),
            metric_type=metric_type,
            agent_id=data.get("agent_id", ""),
            value=data.get("value", 0.0),
            timestamp=timestamp,
            labels=data.get("labels", {}),
        )

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Optional
import logging


@dataclass
class TrendAnalysis:
    """Analysis of metric trends over time.
    
    Represents the directional trend of a specific metric type,
    including the magnitude of change and confidence in the analysis.
    
    Attributes:
        metric_type: The type of metric being analyzed.
        direction: Trend direction - "improving", "stable", or "degrading".
        change_percent: Percentage change in the metric value.
        confidence: Confidence in the trend analysis (0.0 to 1.0).
    
    Requirements: 18.3
    """
    
    metric_type: MetricType
    direction: str  # "improving", "stable", "degrading"
    change_percent: float
    confidence: float
    
    def __post_init__(self) -> None:
        """Validate trend analysis attributes."""
        if self.direction not in ("improving", "stable", "degrading"):
            raise ValueError(f"Invalid direction: {self.direction}")
        if not 0.0 <= self.confidence <= 1.0:
            raise ValueError(f"confidence must be between 0.0 and 1.0, got {self.confidence}")
    
    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary representation."""
        return {
            "metric_type": self.metric_type.value if isinstance(self.metric_type, MetricType) else self.metric_type,
            "direction": self.direction,
            "change_percent": self.change_percent,
            "confidence": self.confidence,
        }


@dataclass
class PerformanceReport:
    """Performance report for an agent over a time period.
    
    Aggregates performance metrics and trends for an agent,
    providing a comprehensive view of agent performance.
    
    Attributes:
        agent_id: ID of the agent this report is for.
        time_period: Duration covered by this report.
        avg_execution_time_ms: Average task execution time in milliseconds.
        total_token_usage: Total tokens consumed during the period.
        error_rate: Error rate as a fraction (0.0 to 1.0).
        user_satisfaction: Average user satisfaction score (0.0 to 1.0).
        task_success_rate: Task completion success rate (0.0 to 1.0).
        trends: List of trend analyses for each metric type.
    
    Requirements: 18.4
    """
    
    agent_id: str
    time_period: timedelta
    avg_execution_time_ms: float
    total_token_usage: int
    error_rate: float
    user_satisfaction: float
    task_success_rate: float
    trends: list[TrendAnalysis] = field(default_factory=list)
    
    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary representation."""
        return {
            "agent_id": self.agent_id,
            "time_period_seconds": self.time_period.total_seconds(),
            "avg_execution_time_ms": self.avg_execution_time_ms,
            "total_token_usage": self.total_token_usage,
            "error_rate": self.error_rate,
            "user_satisfaction": self.user_satisfaction,
            "task_success_rate": self.task_success_rate,
            "trends": [t.to_dict() for t in self.trends],
        }


class AgentPerformanceAnalytics:
    """Collects and analyzes agent performance metrics.
    
    Provides comprehensive performance tracking including metric collection,
    trend analysis, baseline comparison, and degradation detection.
    
    Attributes:
        DEFAULT_RETENTION_DAYS: Default days to retain metrics (default 30).
    
    Requirements: 18.1, 18.2, 18.3, 18.4, 18.5, 18.6
    """
    
    DEFAULT_RETENTION_DAYS: int = 30
    
    def __init__(
        self,
        retention_days: int = DEFAULT_RETENTION_DAYS
    ) -> None:
        """Initialize the analytics system.
        
        Args:
            retention_days: Number of days to retain metrics data.
        """
        self._metrics: dict[str, list[PerformanceMetric]] = {}  # agent_id -> [metrics]
        self._baselines: dict[str, dict[MetricType, float]] = {}  # agent_id -> {type: value}
        self._retention_days = retention_days
        self._logger = logging.getLogger(__name__)
    
    def record_metric(
        self,
        agent_id: str,
        metric_type: MetricType,
        value: float,
        metadata: Optional[dict[str, Any]] = None
    ) -> None:
        """Record a performance metric measurement.
        
        Args:
            agent_id: ID of the agent the metric belongs to.
            metric_type: Type of metric being recorded.
            value: Numeric value of the metric.
            metadata: Optional additional metadata for the metric.
        """
        metric = PerformanceMetric(
            agent_id=agent_id,
            metric_type=metric_type,
            value=value,
            timestamp=datetime.now(),
            labels=metadata or {},
        )
        
        if agent_id not in self._metrics:
            self._metrics[agent_id] = []
        
        self._metrics[agent_id].append(metric)
    
    def get_metrics(
        self,
        agent_id: str,
        metric_type: MetricType,
        period: timedelta
    ) -> list[PerformanceMetric]:
        """Get metrics for an agent within a time period.
        
        Args:
            agent_id: ID of the agent.
            metric_type: Type of metrics to retrieve.
            period: Time period to look back from now.
            
        Returns:
            List of PerformanceMetric instances matching the criteria.
        """
        if agent_id not in self._metrics:
            return []
        
        cutoff = datetime.now() - period
        
        return [
            m for m in self._metrics[agent_id]
            if m.metric_type == metric_type and m.timestamp >= cutoff
        ]
    
    def analyze_trends(
        self,
        agent_id: str,
        metric_type: Optional[MetricType] = None
    ) -> list[TrendAnalysis]:
        """Analyze metric trends for an agent.
        
        Args:
            agent_id: ID of the agent to analyze.
            metric_type: Optional specific metric type. If None, analyzes all types.
            
        Returns:
            List of TrendAnalysis instances for the requested metric types.
        """
        if agent_id not in self._metrics:
            return []
        
        metrics = self._metrics[agent_id]
        trends: list[TrendAnalysis] = []
        
        # Determine which types to analyze
        types_to_analyze = [metric_type] if metric_type else list(MetricType)
        
        for mtype in types_to_analyze:
            type_metrics = [m for m in metrics if m.metric_type == mtype]
            if len(type_metrics) < 2:
                continue
            
            # Sort by timestamp
            type_metrics.sort(key=lambda m: m.timestamp)
            
            # Calculate trend
            first_half = type_metrics[:len(type_metrics) // 2]
            second_half = type_metrics[len(type_metrics) // 2:]
            
            if not first_half or not second_half:
                continue
            
            avg_first = sum(m.value for m in first_half) / len(first_half)
            avg_second = sum(m.value for m in second_half) / len(second_half)
            
            if avg_first == 0:
                change_percent = 100.0 if avg_second > 0 else 0.0
            else:
                change_percent = ((avg_second - avg_first) / abs(avg_first)) * 100
            
            # Determine direction based on metric type
            # For error_rate, lower is better; for others, higher is better
            if mtype in (MetricType.ERROR_RATE, MetricType.EXECUTION_TIME, MetricType.TOKEN_USAGE):
                # Lower is better
                if change_percent < -5:
                    direction = "improving"
                elif change_percent > 5:
                    direction = "degrading"
                else:
                    direction = "stable"
            else:
                # Higher is better
                if change_percent > 5:
                    direction = "improving"
                elif change_percent < -5:
                    direction = "degrading"
                else:
                    direction = "stable"
            
            # Confidence based on sample size
            confidence = min(1.0, len(type_metrics) / 20.0)
            
            trends.append(TrendAnalysis(
                metric_type=mtype,
                direction=direction,
                change_percent=change_percent,
                confidence=confidence,
            ))
        
        return trends
    
    def generate_report(
        self,
        agent_id: str,
        period: timedelta
    ) -> PerformanceReport:
        """Generate a comprehensive performance report.
        
        Args:
            agent_id: ID of the agent to report on.
            period: Time period to cover in the report.
            
        Returns:
            PerformanceReport instance with aggregated metrics and trends.
        """
        if agent_id not in self._metrics:
            return PerformanceReport(
                agent_id=agent_id,
                time_period=period,
                avg_execution_time_ms=0.0,
                total_token_usage=0,
                error_rate=0.0,
                user_satisfaction=0.0,
                task_success_rate=0.0,
                trends=[],
            )
        
        metrics = self._metrics[agent_id]
        cutoff = datetime.now() - period
        recent_metrics = [m for m in metrics if m.timestamp >= cutoff]
        
        # Calculate averages
        exec_times = [m.value for m in recent_metrics if m.metric_type == MetricType.EXECUTION_TIME]
        tokens = [m.value for m in recent_metrics if m.metric_type == MetricType.TOKEN_USAGE]
        errors = [m.value for m in recent_metrics if m.metric_type == MetricType.ERROR_RATE]
        satisfaction = [m.value for m in recent_metrics if m.metric_type == MetricType.USER_SATISFACTION]
        success = [m.value for m in recent_metrics if m.metric_type == MetricType.TASK_SUCCESS]
        
        report = PerformanceReport(
            agent_id=agent_id,
            time_period=period,
            avg_execution_time_ms=sum(exec_times) / len(exec_times) if exec_times else 0.0,
            total_token_usage=int(sum(tokens)),
            error_rate=sum(errors) / len(errors) if errors else 0.0,
            user_satisfaction=sum(satisfaction) / len(satisfaction) if satisfaction else 0.0,
            task_success_rate=sum(success) / len(success) if success else 0.0,
            trends=self.analyze_trends(agent_id),
        )
        
        return report
    
    def detect_degradation(
        self,
        agent_id: str
    ) -> Optional[str]:
        """Detect performance degradation for an agent.
        
        Compares recent performance against baseline to identify
        significant degradation.
        
        Args:
            agent_id: ID of the agent to check.
            
        Returns:
            Description of degradation if detected, None otherwise.
        """
        if agent_id not in self._baselines:
            return None
        
        baseline = self._baselines[agent_id]
        trends = self.analyze_trends(agent_id)
        
        degradations: list[str] = []
        
        for trend in trends:
            if trend.direction == "degrading" and trend.confidence >= 0.5:
                degradations.append(
                    f"{trend.metric_type.value} degraded by {abs(trend.change_percent):.1f}%"
                )
        
        if degradations:
            return f"Performance degradation detected: {'; '.join(degradations)}"
        
        return None
    
    def compare_to_baseline(
        self,
        agent_id: str
    ) -> float:
        """Compare current performance to baseline.
        
        Returns a score indicating how current performance compares
        to the established baseline. Positive values indicate better
        than baseline, negative indicates worse.
        
        Args:
            agent_id: ID of the agent to compare.
            
        Returns:
            Comparison score (-1.0 to 1.0), or 0.0 if no baseline.
        """
        if agent_id not in self._baselines:
            return 0.0
        
        baseline = self._baselines[agent_id]
        report = self.generate_report(agent_id, timedelta(hours=1))
        
        scores: list[float] = []
        
        # Compare execution time (lower is better)
        if MetricType.EXECUTION_TIME in baseline:
            base = baseline[MetricType.EXECUTION_TIME]
            if base > 0:
                score = (base - report.avg_execution_time_ms) / base
                scores.append(max(-1.0, min(1.0, score)))
        
        # Compare error rate (lower is better)
        if MetricType.ERROR_RATE in baseline:
            base = baseline[MetricType.ERROR_RATE]
            if base > 0:
                score = (base - report.error_rate) / base
                scores.append(max(-1.0, min(1.0, score)))
        
        # Compare task success (higher is better)
        if MetricType.TASK_SUCCESS in baseline:
            base = baseline[MetricType.TASK_SUCCESS]
            if base > 0:
                score = (report.task_success_rate - base) / base
                scores.append(max(-1.0, min(1.0, score)))
        
        return sum(scores) / len(scores) if scores else 0.0
    
    def set_baseline(
        self,
        agent_id: str,
        metrics: dict[MetricType, float]
    ) -> None:
        """Set baseline metrics for an agent.
        
        Baselines are used for comparison to detect degradation
        and measure improvement.
        
        Args:
            agent_id: ID of the agent.
            metrics: Dictionary mapping metric types to baseline values.
        """
        self._baselines[agent_id] = metrics.copy()
    
    def cleanup_old_metrics(self) -> int:
        """Remove metrics older than retention period.
        
        Returns:
            Number of metrics removed.
        """
        cutoff = datetime.now() - timedelta(days=self._retention_days)
        removed_count = 0
        
        for agent_id in list(self._metrics.keys()):
            original_count = len(self._metrics[agent_id])
            self._metrics[agent_id] = [
                m for m in self._metrics[agent_id]
                if m.timestamp >= cutoff
            ]
            removed_count += original_count - len(self._metrics[agent_id])
        
        return removed_count

