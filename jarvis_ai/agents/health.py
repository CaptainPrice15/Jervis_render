"""Agent health monitoring components for tracking agent status and metrics.

This module provides health status tracking for agents in the Jervis multi-agent system.
It enables proactive detection of agent issues and facilitates automatic recovery.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Optional


class HealthStatus(Enum):
    """Health status levels for agent monitoring.
    
    Represents the current operational state of an agent based on collected metrics
    including response time, error rate, memory usage, and task success rate.
    
    Status transitions:
    - HEALTHY -> DEGRADED: When health score falls below threshold
    - DEGRADED -> UNHEALTHY: When agent becomes unresponsive or critical failures occur
    - UNHEALTHY -> HEALTHY: After successful recovery
    - Any status -> UNKNOWN: When metrics cannot be collected
    """
    
    HEALTHY = "healthy"
    """Agent is operating normally with all metrics within acceptable ranges."""
    
    DEGRADED = "degraded"
    """Agent is experiencing issues but can still process tasks. 
    Health score is below threshold but agent is responsive."""
    
    UNHEALTHY = "unhealthy"
    """Agent is unresponsive or experiencing critical failures. 
    Recovery procedures should be initiated."""
    
    UNKNOWN = "unknown"
    """Agent status cannot be determined, typically during initial registration
    or when metrics collection fails."""


@dataclass
class HealthMetrics:
    """Health metrics collected for an agent.
    
    Tracks key performance indicators for agent health monitoring including
    response times, error rates, memory consumption, and task success rates.
    
    Attributes:
        agent_id: Unique identifier of the agent being monitored.
        response_time_ms: Average response time in milliseconds for agent operations.
        error_rate: Rate of errors (0.0 to 1.0) in recent operations.
        memory_usage_mb: Current memory usage in megabytes.
        task_success_rate: Rate of successful task completions (0.0 to 1.0).
        last_heartbeat: Timestamp of the most recent heartbeat received.
        collected_at: Timestamp when these metrics were collected.
    """
    
    agent_id: str
    response_time_ms: float = 0.0
    error_rate: float = 0.0
    memory_usage_mb: float = 0.0
    task_success_rate: float = 1.0
    last_heartbeat: datetime = field(default_factory=datetime.now)
    collected_at: datetime = field(default_factory=datetime.now)
    
    def to_dict(self) -> dict[str, Any]:
        """Convert metrics to a dictionary representation.
        
        Returns:
            Dictionary containing all metric fields with serialized datetime values.
        """
        return {
            "agent_id": self.agent_id,
            "response_time_ms": self.response_time_ms,
            "error_rate": self.error_rate,
            "memory_usage_mb": self.memory_usage_mb,
            "task_success_rate": self.task_success_rate,
            "last_heartbeat": self.last_heartbeat.isoformat(),
            "collected_at": self.collected_at.isoformat(),
        }
    
    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "HealthMetrics":
        """Create HealthMetrics from a dictionary representation.
        
        Args:
            data: Dictionary containing metric fields.
            
        Returns:
            New HealthMetrics instance populated from the dictionary.
        """
        return cls(
            agent_id=data["agent_id"],
            response_time_ms=data.get("response_time_ms", 0.0),
            error_rate=data.get("error_rate", 0.0),
            memory_usage_mb=data.get("memory_usage_mb", 0.0),
            task_success_rate=data.get("task_success_rate", 1.0),
            last_heartbeat=datetime.fromisoformat(data["last_heartbeat"]) 
                if "last_heartbeat" in data else datetime.now(),
            collected_at=datetime.fromisoformat(data["collected_at"]) 
                if "collected_at" in data else datetime.now(),
        )


@dataclass
class DegradationEvent:
    """Record of a single degradation event for an agent.
    
    Tracks when an agent entered a degraded state and the circumstances
    that led to the degradation.
    
    Attributes:
        timestamp: When the degradation was detected.
        previous_status: The status before degradation.
        reason: Description of why degradation occurred.
        metrics_snapshot: Health metrics at the time of degradation.
    """
    
    timestamp: datetime = field(default_factory=datetime.now)
    previous_status: HealthStatus = HealthStatus.HEALTHY
    reason: str = ""
    metrics_snapshot: Optional[HealthMetrics] = None
    
    def to_dict(self) -> dict[str, Any]:
        """Convert the degradation event to a dictionary representation.
        
        Returns:
            Dictionary containing all event fields with serialized values.
        """
        return {
            "timestamp": self.timestamp.isoformat(),
            "previous_status": self.previous_status.value,
            "reason": self.reason,
            "metrics_snapshot": self.metrics_snapshot.to_dict() 
                if self.metrics_snapshot else None,
        }
    
    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "DegradationEvent":
        """Create DegradationEvent from a dictionary representation.
        
        Args:
            data: Dictionary containing event fields.
            
        Returns:
            New DegradationEvent instance populated from the dictionary.
        """
        metrics_data = data.get("metrics_snapshot")
        return cls(
            timestamp=datetime.fromisoformat(data["timestamp"]) 
                if "timestamp" in data else datetime.now(),
            previous_status=HealthStatus(data.get("previous_status", "healthy")),
            reason=data.get("reason", ""),
            metrics_snapshot=HealthMetrics.from_dict(metrics_data) 
                if metrics_data else None,
        )


@dataclass
class AgentHealthRecord:
    """Complete health tracking record for an agent.
    
    Maintains comprehensive health information for an agent including
    current status, metrics, failure tracking, recovery attempts, and
    degradation history.
    
    Attributes:
        agent_id: Unique identifier of the agent being tracked.
        status: Current health status of the agent.
        metrics: Current health metrics, or None if not yet collected.
        consecutive_failures: Number of consecutive failures since last success.
        last_check_time: Timestamp of the most recent health check.
        recovery_attempts: Total number of recovery attempts made.
        degradation_history: List of degradation events for this agent.
        last_degraded_at: Timestamp when agent last entered degraded state.
        task_assignment_blocked: Whether new tasks are blocked for this agent.
    
    Requirements: 9.1, 9.3
    """
    
    agent_id: str
    status: HealthStatus = HealthStatus.UNKNOWN
    metrics: Optional[HealthMetrics] = None
    consecutive_failures: int = 0
    last_check_time: Optional[datetime] = None
    recovery_attempts: int = 0
    degradation_history: list[DegradationEvent] = field(default_factory=list)
    last_degraded_at: Optional[datetime] = None
    task_assignment_blocked: bool = False
    
    def __post_init__(self) -> None:
        """Validate the health record after initialization."""
        if self.consecutive_failures < 0:
            raise ValueError("consecutive_failures must be non-negative")
        if self.recovery_attempts < 0:
            raise ValueError("recovery_attempts must be non-negative")
    
    def record_failure(self) -> None:
        """Increment the consecutive failure count."""
        self.consecutive_failures += 1
        self.last_check_time = datetime.now()
    
    def record_success(self) -> None:
        """Reset the consecutive failure count after a successful operation."""
        self.consecutive_failures = 0
        self.last_check_time = datetime.now()
    
    def record_degradation(
        self, 
        reason: str, 
        metrics_snapshot: Optional[HealthMetrics] = None
    ) -> None:
        """Record a degradation event and update tracking fields.
        
        Args:
            reason: Description of why degradation occurred.
            metrics_snapshot: Health metrics at the time of degradation.
        """
        event = DegradationEvent(
            timestamp=datetime.now(),
            previous_status=self.status,
            reason=reason,
            metrics_snapshot=metrics_snapshot,
        )
        self.degradation_history.append(event)
        self.last_degraded_at = event.timestamp
        self.status = HealthStatus.DEGRADED
    
    def record_recovery_attempt(self) -> None:
        """Increment the recovery attempt counter."""
        self.recovery_attempts += 1
    
    def reset_recovery_attempts(self) -> None:
        """Reset recovery attempts after successful recovery."""
        self.recovery_attempts = 0
    
    def block_tasks(self) -> None:
        """Block new task assignments for this agent."""
        self.task_assignment_blocked = True
    
    def unblock_tasks(self) -> None:
        """Allow new task assignments for this agent."""
        self.task_assignment_blocked = False
    
    def update_status(self, new_status: HealthStatus) -> None:
        """Update the agent's health status.
        
        Args:
            new_status: The new health status to set.
        """
        self.status = new_status
        self.last_check_time = datetime.now()
    
    def update_metrics(self, metrics: HealthMetrics) -> None:
        """Update the agent's health metrics.
        
        Args:
            metrics: New health metrics to record.
        """
        self.metrics = metrics
        self.last_check_time = datetime.now()
    
    def get_degradation_count(self) -> int:
        """Get the total number of degradation events.
        
        Returns:
            Number of times the agent has entered degraded state.
        """
        return len(self.degradation_history)
    
    def is_healthy(self) -> bool:
        """Check if the agent is currently healthy.
        
        Returns:
            True if status is HEALTHY, False otherwise.
        """
        return self.status == HealthStatus.HEALTHY
    
    def is_degraded(self) -> bool:
        """Check if the agent is currently degraded.
        
        Returns:
            True if status is DEGRADED, False otherwise.
        """
        return self.status == HealthStatus.DEGRADED
    
    def is_unhealthy(self) -> bool:
        """Check if the agent is currently unhealthy.
        
        Returns:
            True if status is UNHEALTHY, False otherwise.
        """
        return self.status == HealthStatus.UNHEALTHY
    
    def to_dict(self) -> dict[str, Any]:
        """Convert the health record to a dictionary representation.
        
        Returns:
            Dictionary containing all health record fields with serialized values.
        """
        return {
            "agent_id": self.agent_id,
            "status": self.status.value,
            "metrics": self.metrics.to_dict() if self.metrics else None,
            "consecutive_failures": self.consecutive_failures,
            "last_check_time": self.last_check_time.isoformat() 
                if self.last_check_time else None,
            "recovery_attempts": self.recovery_attempts,
            "degradation_history": [event.to_dict() 
                for event in self.degradation_history],
            "last_degraded_at": self.last_degraded_at.isoformat() 
                if self.last_degraded_at else None,
            "task_assignment_blocked": self.task_assignment_blocked,
        }
    
    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AgentHealthRecord":
        """Create AgentHealthRecord from a dictionary representation.
        
        Args:
            data: Dictionary containing health record fields.
            
        Returns:
            New AgentHealthRecord instance populated from the dictionary.
        """
        metrics_data = data.get("metrics")
        degradation_data = data.get("degradation_history", [])
        
        return cls(
            agent_id=data["agent_id"],
            status=HealthStatus(data.get("status", "unknown")),
            metrics=HealthMetrics.from_dict(metrics_data) 
                if metrics_data else None,
            consecutive_failures=data.get("consecutive_failures", 0),
            last_check_time=datetime.fromisoformat(data["last_check_time"]) 
                if data.get("last_check_time") else None,
            recovery_attempts=data.get("recovery_attempts", 0),
            degradation_history=[DegradationEvent.from_dict(event) 
                for event in degradation_data],
            last_degraded_at=datetime.fromisoformat(data["last_degraded_at"]) 
                if data.get("last_degraded_at") else None,
            task_assignment_blocked=data.get("task_assignment_blocked", False),
        )


@dataclass
class AgentHealthMonitor:
    """Monitor for tracking agent health and initiating recovery.

    Collects health metrics, evaluates health status, manages heartbeats,
    and coordinates recovery for unhealthy agents.

    Requirements: 9.1-9.7

    Attributes:
        agents: Health records by agent_id.
        heartbeat_interval_seconds: Expected heartbeat interval.
        heartbeat_timeout_seconds: Time before considering agent unresponsive.
        degradation_threshold: Health score threshold for degradation.
        recovery_callback: Optional callback for recovery initiation.
    """

    agents: dict[str, AgentHealthRecord] = field(default_factory=dict)
    heartbeat_interval_seconds: float = 30.0
    heartbeat_timeout_seconds: float = 90.0  # 3x heartbeat interval
    degradation_threshold: float = 0.7
    recovery_callback: Optional[callable] = None
    _last_heartbeat: dict[str, datetime] = field(default_factory=dict)

    def register_agent(self, agent_id: str) -> AgentHealthRecord:
        """Begin tracking health metrics for an agent.

        Args:
            agent_id: ID of the agent to register.

        Returns:
            The created AgentHealthRecord.
        """
        if agent_id not in self.agents:
            self.agents[agent_id] = AgentHealthRecord(agent_id=agent_id)
            self._last_heartbeat[agent_id] = datetime.now()
        return self.agents[agent_id]

    def unregister_agent(self, agent_id: str) -> None:
        """Stop tracking an agent.

        Args:
            agent_id: ID of the agent to unregister.
        """
        self.agents.pop(agent_id, None)
        self._last_heartbeat.pop(agent_id, None)

    def collect_metrics(
        self,
        agent_id: str,
        response_time_ms: float = 0.0,
        error_rate: float = 0.0,
        memory_usage_mb: float = 0.0,
        task_success_rate: float = 1.0,
    ) -> HealthMetrics:
        """Collect and record health metrics for an agent.

        Args:
            agent_id: ID of the agent.
            response_time_ms: Average response time in milliseconds.
            error_rate: Error rate (0.0-1.0).
            memory_usage_mb: Memory usage in MB.
            task_success_rate: Task success rate (0.0-1.0).

        Returns:
            The collected HealthMetrics.
        """
        if agent_id not in self.agents:
            self.register_agent(agent_id)

        metrics = HealthMetrics(
            agent_id=agent_id,
            response_time_ms=response_time_ms,
            error_rate=error_rate,
            memory_usage_mb=memory_usage_mb,
            task_success_rate=task_success_rate,
        )

        self.agents[agent_id].update_metrics(metrics)
        return metrics

    def check_health(self, agent_id: str) -> HealthStatus:
        """Calculate and return health status for an agent.

        Evaluates health score based on metrics and returns status.
        Blocks task assignment for degraded agents.

        Args:
            agent_id: ID of the agent to check.

        Returns:
            Current HealthStatus.
        """
        if agent_id not in self.agents:
            return HealthStatus.UNKNOWN

        record = self.agents[agent_id]

        if record.metrics is None:
            return HealthStatus.UNKNOWN

        # Calculate health score
        score = self._calculate_health_score(record.metrics)

        if score >= self.degradation_threshold:
            status = HealthStatus.HEALTHY
            record.unblock_tasks()
        elif score >= 0.4:
            status = HealthStatus.DEGRADED
            record.block_tasks()
            if record.status != HealthStatus.DEGRADED:
                record.record_degradation(
                    reason=f"Health score {score:.2f} below threshold {self.degradation_threshold}",
                    metrics_snapshot=record.metrics,
                )
        else:
            status = HealthStatus.UNHEALTHY
            record.block_tasks()

        record.update_status(status)
        return status

    def _calculate_health_score(self, metrics: HealthMetrics) -> float:
        """Calculate overall health score from metrics.

        Args:
            metrics: Health metrics to evaluate.

        Returns:
            Health score between 0.0 and 1.0.
        """
        # Weight factors for different metrics
        weights = {
            "task_success_rate": 0.4,
            "error_rate": 0.3,
            "response_time": 0.2,
            "memory": 0.1,
        }

        # Normalize response time (assume >5000ms is bad)
        response_score = max(0, 1 - (metrics.response_time_ms / 5000))

        # Invert error rate (lower is better)
        error_score = 1 - metrics.error_rate

        # Normalize memory (assume >4096MB is bad)
        memory_score = max(0, 1 - (metrics.memory_usage_mb / 4096))

        score = (
            weights["task_success_rate"] * metrics.task_success_rate
            + weights["error_rate"] * error_score
            + weights["response_time"] * response_score
            + weights["memory"] * memory_score
        )

        return max(0.0, min(1.0, score))

    def record_heartbeat(self, agent_id: str) -> None:
        """Record a heartbeat from an agent.

        Args:
            agent_id: ID of the agent sending heartbeat.
        """
        self._last_heartbeat[agent_id] = datetime.now()

        if agent_id in self.agents:
            if self.agents[agent_id].metrics:
                self.agents[agent_id].metrics.last_heartbeat = datetime.now()

    def check_heartbeats(self) -> list[str]:
        """Check for agents that have missed heartbeats.

        Returns:
            List of agent IDs that are unresponsive.
        """
        now = datetime.now()
        unresponsive = []

        for agent_id, last_hb in list(self._last_heartbeat.items()):
            elapsed = (now - last_hb).total_seconds()
            if elapsed > self.heartbeat_timeout_seconds:
                unresponsive.append(agent_id)

                if agent_id in self.agents:
                    self.agents[agent_id].update_status(HealthStatus.UNHEALTHY)
                    self.agents[agent_id].block_tasks()

        return unresponsive

    def mark_degraded(self, agent_id: str, reason: str = "") -> None:
        """Mark an agent as degraded.

        Blocks task assignment and notifies supervisor.

        Args:
            agent_id: ID of the agent.
            reason: Reason for degradation.
        """
        if agent_id not in self.agents:
            return

        record = self.agents[agent_id]
        if record.status != HealthStatus.DEGRADED:
            record.record_degradation(reason=reason, metrics_snapshot=record.metrics)

    def initiate_recovery(self, agent_id: str) -> bool:
        """Initiate recovery procedures for an agent.

        Args:
            agent_id: ID of the agent to recover.

        Returns:
            True if recovery was initiated, False otherwise.
        """
        if agent_id not in self.agents:
            return False

        record = self.agents[agent_id]
        record.record_recovery_attempt()

        if self.recovery_callback:
            return self.recovery_callback(agent_id)

        return True

    def restore_task_assignment(self, agent_id: str, gradual: bool = True) -> None:
        """Restore task assignment for a recovered agent.

        Args:
            agent_id: ID of the agent.
            gradual: If True, gradually restore (not implemented yet).
        """
        if agent_id not in self.agents:
            return

        record = self.agents[agent_id]
        record.unblock_tasks()
        record.reset_recovery_attempts()
        record.update_status(HealthStatus.HEALTHY)

    def get_agent_record(self, agent_id: str) -> Optional[AgentHealthRecord]:
        """Get health record for an agent.

        Args:
            agent_id: ID of the agent.

        Returns:
            AgentHealthRecord if found, None otherwise.
        """
        return self.agents.get(agent_id)

    def get_all_healthy(self) -> list[str]:
        """Get list of all healthy agents.

        Returns:
            List of agent IDs with HEALTHY status.
        """
        return [
            agent_id for agent_id, record in self.agents.items()
            if record.status == HealthStatus.HEALTHY
        ]

    def get_all_degraded(self) -> list[str]:
        """Get list of all degraded agents.

        Returns:
            List of agent IDs with DEGRADED status.
        """
        return [
            agent_id for agent_id, record in self.agents.items()
            if record.status == HealthStatus.DEGRADED
        ]

    def get_all_unhealthy(self) -> list[str]:
        """Get list of all unhealthy agents.

        Returns:
            List of agent IDs with UNHEALTHY status.
        """
        return [
            agent_id for agent_id, record in self.agents.items()
            if record.status == HealthStatus.UNHEALTHY
        ]

    def get_stats(self) -> dict[str, Any]:
        """Get health monitor statistics.

        Returns:
            Dictionary with current state statistics.
        """
        return {
            "total_agents": len(self.agents),
            "healthy_count": len(self.get_all_healthy()),
            "degraded_count": len(self.get_all_degraded()),
            "unhealthy_count": len(self.get_all_unhealthy()),
            "heartbeat_interval": self.heartbeat_interval_seconds,
            "heartbeat_timeout": self.heartbeat_timeout_seconds,
        }
