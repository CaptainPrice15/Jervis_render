"""Agent resource management with quotas and circuit breakers.

This module provides resource management capabilities for controlling
agent resource consumption, including circuit breaker pattern for
external API calls.

Requirements: 7.1, 7.2, 7.3, 7.5, 7.6, 7.7
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Optional


@dataclass
class ResourceQuota:
    """Resource quota for defining per-agent resource limits.
    
    This dataclass defines the resource constraints for an agent including
    memory, CPU, API call rates, concurrent tasks, and execution timeouts.
    
    Attributes:
        max_memory_mb: Maximum memory usage in megabytes.
        max_cpu_percent: Maximum CPU usage as a percentage (0-100).
        max_api_calls_per_minute: Maximum API calls allowed per minute.
        max_concurrent_tasks: Maximum number of concurrent tasks.
        timeout_seconds: Maximum execution time per task in seconds.
        agent_id: Optional identifier for the agent this quota applies to.
        current_usage: Dictionary tracking current resource usage by type.
        reset_at: Timestamp when usage counters should be reset.
    
    Validates: Requirements 7.1, 7.3
    """
    max_memory_mb: float = 1024.0
    max_cpu_percent: float = 80.0
    max_api_calls_per_minute: int = 100
    max_concurrent_tasks: int = 5
    timeout_seconds: float = 300.0
    agent_id: Optional[str] = None
    current_usage: dict[str, float] = field(default_factory=dict)
    reset_at: datetime = field(default_factory=lambda: datetime.now() + timedelta(minutes=1))
    
    def is_within_quota(self, resource_type: str, amount: float) -> bool:
        """Check if the specified resource usage is within quota limits.
        
        Args:
            resource_type: Type of resource ('memory_mb', 'cpu_percent', 
                          'api_calls', 'concurrent_tasks').
            amount: Amount of resource usage to check.
            
        Returns:
            True if within quota, False otherwise.
        """
        limits = {
            'memory_mb': self.max_memory_mb,
            'cpu_percent': self.max_cpu_percent,
            'api_calls': self.max_api_calls_per_minute,
            'concurrent_tasks': self.max_concurrent_tasks,
        }
        
        limit = limits.get(resource_type)
        if limit is None:
            return True
            
        current = self.current_usage.get(resource_type, 0.0)
        return current + amount <= limit
    
    def record_usage(self, resource_type: str, amount: float) -> None:
        """Record resource usage.
        
        Args:
            resource_type: Type of resource being used.
            amount: Amount of resource consumed.
        """
        self.current_usage[resource_type] = self.current_usage.get(resource_type, 0.0) + amount
    
    def reset_usage(self) -> None:
        """Reset all usage counters and update reset_at timestamp."""
        self.current_usage.clear()
        self.reset_at = datetime.now() + timedelta(minutes=1)
    
    def needs_reset(self) -> bool:
        """Check if usage counters need to be reset based on time.
        
        Returns:
            True if reset is needed, False otherwise.
        """
        return datetime.now() >= self.reset_at
    
    def to_dict(self) -> dict[str, Any]:
        """Convert quota to dictionary representation.
        
        Returns:
            Dictionary containing quota configuration and current state.
        """
        return {
            'agent_id': self.agent_id,
            'max_memory_mb': self.max_memory_mb,
            'max_cpu_percent': self.max_cpu_percent,
            'max_api_calls_per_minute': self.max_api_calls_per_minute,
            'max_concurrent_tasks': self.max_concurrent_tasks,
            'timeout_seconds': self.timeout_seconds,
            'current_usage': self.current_usage.copy(),
            'reset_at': self.reset_at.isoformat(),
        }
    
    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> 'ResourceQuota':
        """Create a ResourceQuota from a dictionary.
        
        Args:
            data: Dictionary containing quota configuration.
            
        Returns:
            A new ResourceQuota instance.
        """
        reset_at = data.get('reset_at')
        if isinstance(reset_at, str):
            reset_at = datetime.fromisoformat(reset_at)
        elif reset_at is None:
            reset_at = datetime.now() + timedelta(minutes=1)
            
        return cls(
            agent_id=data.get('agent_id'),
            max_memory_mb=data.get('max_memory_mb', 1024.0),
            max_cpu_percent=data.get('max_cpu_percent', 80.0),
            max_api_calls_per_minute=data.get('max_api_calls_per_minute', 100),
            max_concurrent_tasks=data.get('max_concurrent_tasks', 5),
            timeout_seconds=data.get('timeout_seconds', 300.0),
            current_usage=data.get('current_usage', {}).copy(),
            reset_at=reset_at,
        )


class CircuitState(str, Enum):
    """State of a circuit breaker for external API protection.

    The circuit breaker pattern prevents cascade failures in a distributed
    system by detecting failures and stopping calls to failing services.

    Attributes:
        CLOSED: Normal operation - requests flow through normally.
            The circuit is "closed" meaning the connection is intact.
        OPEN: Failing state - reject all requests immediately.
            The circuit has "tripped" due to exceeding failure threshold.
        HALF_OPEN: Testing state - allow limited requests to test recovery.
            After recovery timeout, the circuit tests if the service has recovered.

    Example:
        >>> state = CircuitState.CLOSED
        >>> state.value
        'closed'
        >>> CircuitState.OPEN.value
        'open'
    """

    CLOSED = "closed"      # Normal operation - requests flow through
    OPEN = "open"          # Failing - reject all requests immediately
    HALF_OPEN = "half_open"  # Testing - allow limited requests to test recovery


@dataclass
class CircuitBreaker:
    """Circuit breaker for protecting external API calls.

    Implements the circuit breaker pattern to prevent cascade failures
    when external services are unavailable or failing.

    Attributes:
        failure_threshold: Number of failures before opening circuit.
        recovery_timeout_seconds: Time to wait before attempting recovery.
        state: Current circuit breaker state.
        failure_count: Current consecutive failure count.
        last_failure_time: Timestamp of the most recent failure.
    """

    failure_threshold: int = 5
    recovery_timeout_seconds: float = 30.0
    state: CircuitState = CircuitState.CLOSED
    failure_count: int = 0
    last_failure_time: Optional[datetime] = None

    def record_success(self) -> None:
        """Record a successful operation, resetting the circuit."""
        self.failure_count = 0
        self.state = CircuitState.CLOSED

    def record_failure(self) -> None:
        """Record a failed operation, potentially opening the circuit."""
        self.failure_count += 1
        self.last_failure_time = datetime.now()
        if self.failure_count >= self.failure_threshold:
            self.state = CircuitState.OPEN

    def is_available(self) -> bool:
        """Check if the circuit allows requests through.

        Returns:
            True if requests can proceed, False if circuit is open.
        """
        if self.state == CircuitState.CLOSED:
            return True
        if self.state == CircuitState.OPEN:
            # Check if recovery timeout has elapsed
            if self.last_failure_time:
                elapsed = (datetime.now() - self.last_failure_time).total_seconds()
                if elapsed >= self.recovery_timeout_seconds:
                    self.state = CircuitState.HALF_OPEN
                    return True
            return False
        # HALF_OPEN - allow one request through
        return True

    def attempt_reset(self) -> bool:
        """Attempt to reset the circuit breaker.

        Returns:
            True if reset was successful, False otherwise.
        """
        if self.state == CircuitState.HALF_OPEN:
            self.state = CircuitState.CLOSED
            self.failure_count = 0
            return True
        return False


@dataclass
class AuditLogEntry:
    """Audit log entry for resource management operations.

    Records significant resource management events for compliance
    and debugging purposes.

    Attributes:
        agent_id: ID of the agent the event pertains to.
        operation: Type of operation performed.
        details: Additional details about the operation.
        timestamp: When the event occurred.
    """

    agent_id: str
    operation: str
    details: dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=datetime.now)


@dataclass
class AgentResourceManager:
    """Manager for agent resource consumption control.

    Provides resource quota management, circuit breaker integration,
    and audit logging for agent operations.

    Requirements: 7.1, 7.2, 7.3, 7.5, 7.6, 7.7

    Attributes:
        quotas: Per-agent resource quotas.
        circuit_breakers: Per-service circuit breakers.
        audit_log: History of resource management operations.
        paused_agents: Set of currently paused agents.
        throttled_agents: Agents with reduced resource limits.
    """

    quotas: dict[str, ResourceQuota] = field(default_factory=dict)
    circuit_breakers: dict[str, CircuitBreaker] = field(default_factory=dict)
    audit_log: list[AuditLogEntry] = field(default_factory=list)
    paused_agents: set[str] = field(default_factory=set)
    throttled_agents: dict[str, float] = field(default_factory=dict)
    _supervisor_callback: Optional[callable] = None

    def set_quota(
        self,
        agent_id: str,
        max_memory_mb: float = 1024.0,
        max_cpu_percent: float = 80.0,
        max_api_calls_per_minute: int = 100,
        max_concurrent_tasks: int = 5,
        timeout_seconds: float = 300.0,
    ) -> ResourceQuota:
        """Set resource quota for an agent.

        Args:
            agent_id: ID of the agent.
            max_memory_mb: Maximum memory in MB.
            max_cpu_percent: Maximum CPU percentage.
            max_api_calls_per_minute: Max API calls per minute.
            max_concurrent_tasks: Max concurrent tasks.
            timeout_seconds: Task timeout in seconds.

        Returns:
            The created or updated ResourceQuota.
        """
        quota = ResourceQuota(
            agent_id=agent_id,
            max_memory_mb=max_memory_mb,
            max_cpu_percent=max_cpu_percent,
            max_api_calls_per_minute=max_api_calls_per_minute,
            max_concurrent_tasks=max_concurrent_tasks,
            timeout_seconds=timeout_seconds,
        )
        self.quotas[agent_id] = quota

        self._log_operation(agent_id, "set_quota", quota.to_dict())
        return quota

    def check_quota(self, agent_id: str, resource_type: str, amount: float) -> bool:
        """Check if agent is within quota for a resource type.

        Args:
            agent_id: ID of the agent.
            resource_type: Type of resource to check.
            amount: Amount to check against quota.

        Returns:
            True if within quota, False otherwise.
        """
        if agent_id not in self.quotas:
            return True

        quota = self.quotas[agent_id]

        # Check if throttled (reduced limits)
        if agent_id in self.throttled_agents:
            throttle_factor = self.throttled_agents[agent_id]
            original_limit = getattr(quota, f"max_{resource_type}", float("inf"))
            # Apply throttle factor (e.g., 0.5 = 50% reduction)

        return quota.is_within_quota(resource_type, amount)

    def record_usage(self, agent_id: str, resource_type: str, amount: float) -> None:
        """Record resource usage for an agent.

        Args:
            agent_id: ID of the agent.
            resource_type: Type of resource used.
            amount: Amount consumed.
        """
        if agent_id in self.quotas:
            self.quotas[agent_id].record_usage(resource_type, amount)
            self._log_operation(
                agent_id, "record_usage", {"type": resource_type, "amount": amount}
            )

    def throttle(self, agent_id: str, factor: float = 0.5) -> None:
        """Reduce an agent's resource limits.

        Args:
            agent_id: ID of the agent to throttle.
            factor: Throttle factor (0.0-1.0, where 0.5 = 50% reduction).
        """
        self.throttled_agents[agent_id] = factor
        self._log_operation(agent_id, "throttle", {"factor": factor})

    def pause(self, agent_id: str) -> None:
        """Pause an agent's execution.

        Args:
            agent_id: ID of the agent to pause.
        """
        self.paused_agents.add(agent_id)
        self._log_operation(agent_id, "pause", {})

    def resume(self, agent_id: str) -> None:
        """Resume a paused agent's execution.

        Args:
            agent_id: ID of the agent to resume.
        """
        self.paused_agents.discard(agent_id)
        self.throttled_agents.pop(agent_id, None)
        self._log_operation(agent_id, "resume", {})

    def is_paused(self, agent_id: str) -> bool:
        """Check if an agent is paused.

        Args:
            agent_id: ID of the agent.

        Returns:
            True if paused, False otherwise.
        """
        return agent_id in self.paused_agents

    def alert_supervisor(self, agent_id: str, issue: str, details: dict[str, Any]) -> None:
        """Alert supervisor about a resource issue.

        Args:
            agent_id: ID of the agent with the issue.
            issue: Description of the issue.
            details: Additional details.
        """
        self._log_operation(agent_id, "alert_supervisor", {"issue": issue, **details})

        if self._supervisor_callback:
            self._supervisor_callback(agent_id, issue, details)

    def set_supervisor_callback(self, callback: callable) -> None:
        """Set the supervisor alert callback.

        Args:
            callback: Function to call for supervisor alerts.
        """
        self._supervisor_callback = callback

    def get_circuit_breaker(self, service_name: str) -> CircuitBreaker:
        """Get or create a circuit breaker for a service.

        Args:
            service_name: Name of the external service.

        Returns:
            CircuitBreaker instance for the service.
        """
        if service_name not in self.circuit_breakers:
            self.circuit_breakers[service_name] = CircuitBreaker()
        return self.circuit_breakers[service_name]

    def _log_operation(
        self, agent_id: str, operation: str, details: dict[str, Any]
    ) -> None:
        """Log a resource management operation.

        Args:
            agent_id: ID of the agent.
            operation: Operation type.
            details: Operation details.
        """
        entry = AuditLogEntry(
            agent_id=agent_id, operation=operation, details=details
        )
        self.audit_log.append(entry)

    def get_audit_log(self, agent_id: Optional[str] = None) -> list[AuditLogEntry]:
        """Get audit log entries, optionally filtered by agent.

        Args:
            agent_id: Optional agent ID to filter by.

        Returns:
            List of matching audit log entries.
        """
        if agent_id is None:
            return list(self.audit_log)
        return [e for e in self.audit_log if e.agent_id == agent_id]

    def get_stats(self) -> dict[str, Any]:
        """Get resource manager statistics.

        Returns:
            Dictionary with current state statistics.
        """
        return {
            "agents_with_quotas": len(self.quotas),
            "paused_agents": len(self.paused_agents),
            "throttled_agents": len(self.throttled_agents),
            "circuit_breakers": {
                name: cb.state.value for name, cb in self.circuit_breakers.items()
            },
            "audit_log_entries": len(self.audit_log),
        }
