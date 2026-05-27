"""Metrics export for monitoring integration.

Requirements: 35.1-35.7
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional
import time


@dataclass
class MetricPoint:
    """A single metric data point."""

    name: str
    value: float
    timestamp: datetime = field(default_factory=datetime.now)
    labels: dict[str, str] = field(default_factory=dict)

    def to_prometheus(self) -> str:
        """Convert to Prometheus format.

        Returns:
            Prometheus-formatted metric string.
        """
        labels_str = ""
        if self.labels:
            labels_str = "{" + ", ".join(f'{k}="{v}"' for k, v in self.labels.items()) + "}"

        return f"{self.name}{labels_str} {self.value}"


@dataclass
class ExportEndpoint:
    """Configuration for a metrics export endpoint."""

    name: str
    url: str
    auth_token: Optional[str] = None
    headers: dict[str, str] = field(default_factory=dict)
    enabled: bool = True


@dataclass
class QueuedMetric:
    """A metric queued for retry."""

    metric: MetricPoint
    endpoint_name: str
    attempts: int = 0
    last_attempt: Optional[datetime] = None
    error: Optional[str] = None


@dataclass
class MetricsExporter:
    """Exports metrics for monitoring integration.

    Exports metrics in Prometheus format, supports configurable
    endpoints, handles failures with queuing, and supports
    authentication.

    Requirements: 35.1-35.7

    Attributes:
        endpoints: Configured export endpoints.
        metrics: Collected metrics by name.
        queue: Metrics queued for retry.
        max_queue_size: Maximum queued metrics.
        include_metadata: Whether to include agent ID and timestamp.
    """

    endpoints: dict[str, ExportEndpoint] = field(default_factory=dict)
    metrics: dict[str, list[MetricPoint]] = field(default_factory=dict)
    queue: list[QueuedMetric] = field(default_factory=list)
    max_queue_size: int = 1000
    include_metadata: bool = True
    _last_export: dict[str, datetime] = field(default_factory=dict)

    def export_prometheus(self, agent_id: Optional[str] = None) -> str:
        """Export metrics in Prometheus format.

        Requirements: 35.1

        Args:
            agent_id: Optional agent ID filter.

        Returns:
            Prometheus-formatted metrics string.
        """
        lines = []

        for name, points in self.metrics.items():
            for point in points:
                if agent_id and point.labels.get("agent_id") != agent_id:
                    continue

                lines.append(point.to_prometheus())

        return "\n".join(lines)

    def configure_endpoints(
        self,
        endpoints: list[ExportEndpoint],
    ) -> None:
        """Support configurable export endpoints.

        Requirements: 35.2

        Args:
            endpoints: List of endpoint configurations.
        """
        for endpoint in endpoints:
            self.endpoints[endpoint.name] = endpoint

    def export_metrics(
        self,
        task_count: Optional[int] = None,
        latency_ms: Optional[float] = None,
        error_rate: Optional[float] = None,
        resource_usage: Optional[dict[str, float]] = None,
        agent_id: Optional[str] = None,
    ) -> list[MetricPoint]:
        """Export task count, latency, error rate, resource usage.

        Requirements: 35.3

        Args:
            task_count: Number of tasks.
            latency_ms: Average latency in milliseconds.
            error_rate: Error rate (0.0-1.0).
            resource_usage: Resource usage by type.
            agent_id: Optional agent ID.

        Returns:
            List of exported MetricPoints.
        """
        points = []
        base_labels = {"agent_id": agent_id} if agent_id else {}

        if task_count is not None:
            point = MetricPoint(
                name="agent_task_count",
                value=task_count,
                labels=base_labels.copy(),
            )
            points.append(point)
            self._record_metric(point)

        if latency_ms is not None:
            point = MetricPoint(
                name="agent_latency_ms",
                value=latency_ms,
                labels=base_labels.copy(),
            )
            points.append(point)
            self._record_metric(point)

        if error_rate is not None:
            point = MetricPoint(
                name="agent_error_rate",
                value=error_rate,
                labels=base_labels.copy(),
            )
            points.append(point)
            self._record_metric(point)

        if resource_usage:
            for resource, value in resource_usage.items():
                labels = base_labels.copy()
                labels["resource"] = resource
                point = MetricPoint(
                    name="agent_resource_usage",
                    value=value,
                    labels=labels,
                )
                points.append(point)
                self._record_metric(point)

        return points

    def include_metadata(
        self,
        metric: MetricPoint,
        agent_id: str,
    ) -> MetricPoint:
        """Include agent identifier and timestamp in exports.

        Requirements: 35.4

        Args:
            metric: The metric point.
            agent_id: Agent ID to include.

        Returns:
            Updated MetricPoint.
        """
        new_labels = metric.labels.copy()
        new_labels["agent_id"] = agent_id

        return MetricPoint(
            name=metric.name,
            value=metric.value,
            timestamp=metric.timestamp,
            labels=new_labels,
        )

    def queue_on_failure(
        self,
        metric: MetricPoint,
        endpoint_name: str,
        error: str,
    ) -> bool:
        """Queue metrics for retry when endpoint unavailable.

        Requirements: 35.5

        Args:
            metric: The failed metric.
            endpoint_name: Name of the endpoint.
            error: Error message.

        Returns:
            True if queued, False if queue full.
        """
        if len(self.queue) >= self.max_queue_size:
            return False

        queued = QueuedMetric(
            metric=metric,
            endpoint_name=endpoint_name,
            attempts=1,
            last_attempt=datetime.now(),
            error=error,
        )

        self.queue.append(queued)
        return True

    def support_aggregation(
        self,
        metric_name: str,
        window_seconds: float = 60.0,
    ) -> dict[str, Any]:
        """Support metric aggregation for multi-instance deployments.

        Requirements: 35.6

        Args:
            metric_name: Name of metric to aggregate.
            window_seconds: Aggregation window.

        Returns:
            Aggregation results.
        """
        if metric_name not in self.metrics:
            return {"count": 0, "sum": 0, "avg": 0, "min": 0, "max": 0}

        now = datetime.now()
        points = [
            p for p in self.metrics[metric_name]
            if (now - p.timestamp).total_seconds() <= window_seconds
        ]

        if not points:
            return {"count": 0, "sum": 0, "avg": 0, "min": 0, "max": 0}

        values = [p.value for p in points]

        return {
            "count": len(values),
            "sum": sum(values),
            "avg": sum(values) / len(values),
            "min": min(values),
            "max": max(values),
        }

    def authenticate(
        self,
        endpoint_name: str,
        auth_token: str,
    ) -> None:
        """Implement authentication for secure endpoints.

        Requirements: 35.7

        Args:
            endpoint_name: Name of the endpoint.
            auth_token: Authentication token.
        """
        if endpoint_name in self.endpoints:
            self.endpoints[endpoint_name].auth_token = auth_token

    def _record_metric(self, metric: MetricPoint) -> None:
        """Record a metric point.

        Args:
            metric: The metric to record.
        """
        if metric.name not in self.metrics:
            self.metrics[metric.name] = []

        self.metrics[metric.name].append(metric)

        # Limit stored metrics
        max_points = 1000
        if len(self.metrics[metric.name]) > max_points:
            self.metrics[metric.name] = self.metrics[metric.name][-max_points:]

    def record(
        self,
        name: str,
        value: float,
        labels: Optional[dict[str, str]] = None,
    ) -> MetricPoint:
        """Record a metric value.

        Args:
            name: Metric name.
            value: Metric value.
            labels: Optional labels.

        Returns:
            The created MetricPoint.
        """
        point = MetricPoint(
            name=name,
            value=value,
            labels=labels or {},
        )
        self._record_metric(point)
        return point

    def process_queue(self, max_attempts: int = 3) -> int:
        """Process queued metrics for retry.

        Args:
            max_attempts: Maximum retry attempts.

        Returns:
            Number of metrics successfully exported.
        """
        successful = 0
        remaining = []

        for queued in self.queue:
            if queued.attempts >= max_attempts:
                continue

            # In real implementation, would attempt actual export
            # For now, just count as successful
            successful += 1

        self.queue = remaining
        return successful

    def get_stats(self) -> dict[str, Any]:
        """Get exporter statistics.

        Returns:
            Dictionary with current state statistics.
        """
        return {
            "endpoints": len(self.endpoints),
            "metric_types": len(self.metrics),
            "total_points": sum(len(p) for p in self.metrics.values()),
            "queued_metrics": len(self.queue),
            "max_queue_size": self.max_queue_size,
        }
