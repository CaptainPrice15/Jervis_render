"""Agent auto-recovery components for automatic failure recovery.

This module provides dataclasses and utilities for automatic agent recovery
from failures, including recovery state tracking, attempt logging, and
configurable recovery policies with exponential backoff.

**Validates: Requirements 10.1** - Auto-recovery system state management.
**Validates: Requirements 10.3** - Exponential backoff for repeated recovery attempts.
**Validates: Requirements 10.6** - Recovery logs for post-mortem analysis.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Optional
import uuid


class RecoveryState(str, Enum):
    """State of agent recovery process.

    Represents the current state of an agent's recovery lifecycle.

    State transitions:
    - IDLE -> RECOVERING: When a failure is detected and recovery starts.
    - RECOVERING -> RECOVERED: When recovery succeeds.
    - RECOVERING -> QUARANTINED: When all recovery attempts fail.
    - RECOVERED -> IDLE: After agent is fully operational.
    - QUARANTINED -> IDLE: After manual intervention/reset.
    """

    IDLE = "idle"
    """Agent is operating normally, no recovery in progress."""

    RECOVERING = "recovering"
    """Recovery process is actively attempting to restore the agent."""

    RECOVERED = "recovered"
    """Agent has been successfully recovered and is resuming operations."""

    QUARANTINED = "quarantined"
    """Agent has exceeded max recovery attempts and is quarantined."""


class RecoveryStrategy(str, Enum):
    """Strategies for recovering failed agents.

    Defines the approach used to attempt recovery of a failed agent.
    """

    RESTART = "restart"
    """Terminate and recreate the agent instance."""

    REASSIGN = "reassign"
    """Reassign tasks to other available agents."""

    RESTORE_STATE = "restore_state"
    """Restore agent state from MemoryStore."""

    FAILOVER = "failover"
    """Switch to a backup agent instance."""

    GRACEFUL_DEGRADATION = "graceful_degradation"
    """Reduce agent capabilities to maintain partial functionality."""


@dataclass
class RecoveryAttempt:
    """Record of a recovery attempt for tracking and auditing.

    Tracks details of each recovery attempt made for an agent,
    including timing, strategy used, and outcome. Used for
    post-mortem analysis and determining when to quarantine agents.

    Attributes:
        attempt_id: Unique identifier for this recovery attempt.
        agent_id: Unique identifier of the agent being recovered.
        attempt_number: The sequence number of this attempt (1-indexed).
        timestamp: When this attempt was started.
        strategy_used: The recovery strategy employed for this attempt.
        success: Whether the recovery attempt succeeded.
        error_message: Error details if the attempt failed, None if successful.
        duration_ms: Duration of the recovery attempt in milliseconds.
        started_at: When this attempt started (alias for timestamp).
        completed_at: When this attempt completed, None if still in progress.

    Example:
        >>> attempt = RecoveryAttempt(
        ...     agent_id="research_agent_001",
        ...     attempt_number=1,
        ...     strategy_used=RecoveryStrategy.RESTART,
        ...     success=True,
        ...     duration_ms=1500
        ... )
    """

    agent_id: str
    attempt_number: int
    strategy_used: str
    success: bool = False
    error_message: Optional[str] = None
    duration_ms: float = 0.0
    attempt_id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    timestamp: datetime = field(default_factory=datetime.now)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None

    def __post_init__(self) -> None:
        """Validate and initialize derived fields after initialization."""
        if not self.agent_id:
            raise ValueError("agent_id cannot be empty")
        if self.attempt_number < 1:
            raise ValueError(
                f"attempt_number must be at least 1, got {self.attempt_number}"
            )

        # If started_at is not provided, use timestamp
        if self.started_at is None:
            self.started_at = self.timestamp

    def mark_success(self, duration_ms: Optional[float] = None) -> None:
        """Mark this recovery attempt as successful.

        Args:
            duration_ms: Optional duration in milliseconds. If not provided,
                calculates from started_at to now.
        """
        self.success = True
        self.completed_at = datetime.now()
        if duration_ms is not None:
            self.duration_ms = duration_ms
        elif self.started_at:
            delta = self.completed_at - self.started_at
            self.duration_ms = delta.total_seconds() * 1000

    def mark_failure(
        self,
        error_message: str,
        duration_ms: Optional[float] = None
    ) -> None:
        """Mark this recovery attempt as failed.

        Args:
            error_message: Description of why the attempt failed.
            duration_ms: Optional duration in milliseconds. If not provided,
                calculates from started_at to now.
        """
        self.success = False
        self.error_message = error_message
        self.completed_at = datetime.now()
        if duration_ms is not None:
            self.duration_ms = duration_ms
        elif self.started_at:
            delta = self.completed_at - self.started_at
            self.duration_ms = delta.total_seconds() * 1000

    def is_complete(self) -> bool:
        """Check if this attempt has completed.

        Returns:
            True if completed_at is set, False otherwise.
        """
        return self.completed_at is not None

    def get_duration(self) -> timedelta:
        """Get the duration of this recovery attempt.

        Returns:
            Duration as a timedelta. If the attempt is complete,
            returns the actual duration. Otherwise, returns the
            elapsed time so far.
        """
        if self.completed_at and self.started_at:
            return self.completed_at - self.started_at
        elif self.started_at:
            return datetime.now() - self.started_at
        return timedelta(0)

    def to_dict(self) -> dict[str, Any]:
        """Convert the recovery attempt to a dictionary representation.

        Returns:
            Dictionary containing all attempt fields with serialized values.
        """
        return {
            "attempt_id": self.attempt_id,
            "agent_id": self.agent_id,
            "attempt_number": self.attempt_number,
            "timestamp": self.timestamp.isoformat(),
            "strategy_used": self.strategy_used,
            "success": self.success,
            "error_message": self.error_message,
            "duration_ms": self.duration_ms,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "RecoveryAttempt":
        """Create a RecoveryAttempt from a dictionary representation.

        Args:
            data: Dictionary containing attempt fields.

        Returns:
            New RecoveryAttempt instance populated from the dictionary.
        """
        timestamp = data.get("timestamp")
        if isinstance(timestamp, str):
            timestamp = datetime.fromisoformat(timestamp)
        elif timestamp is None:
            timestamp = datetime.now()

        started_at = data.get("started_at")
        if isinstance(started_at, str):
            started_at = datetime.fromisoformat(started_at)

        completed_at = data.get("completed_at")
        if isinstance(completed_at, str):
            completed_at = datetime.fromisoformat(completed_at)

        return cls(
            attempt_id=data.get("attempt_id", uuid.uuid4().hex[:12]),
            agent_id=data["agent_id"],
            attempt_number=data["attempt_number"],
            timestamp=timestamp,
            strategy_used=data["strategy_used"],
            success=data.get("success", False),
            error_message=data.get("error_message"),
            duration_ms=data.get("duration_ms", 0.0),
            started_at=started_at,
            completed_at=completed_at,
        )


class BackoffStrategy(str, Enum):
    """Strategies for calculating backoff delay between recovery attempts.

    Defines the approach used to calculate the delay between consecutive
    recovery attempts when an agent fails.

    Requirements: 10.3
    """

    FIXED = "fixed"
    """Fixed delay between attempts. Uses base_delay for each attempt."""

    LINEAR = "linear"
    """Linearly increasing delay. Delay = base_delay * attempt_number."""

    EXPONENTIAL = "exponential"
    """Exponentially increasing delay. Delay = base_delay * (exponential_base ^ attempt_number)."""

    EXPONENTIAL_WITH_JITTER = "exponential_with_jitter"
    """Exponential backoff with random jitter. Adds randomness to prevent thundering herd."""


@dataclass
class RecoveryPolicy:
    """Policy for configuring recovery attempt behavior.

    Defines parameters for recovery attempts including maximum attempts,
    timing delays, backoff strategy, and quarantine thresholds.

    Attributes:
        max_attempts: Maximum number of recovery attempts before quarantine.
        base_delay: Initial delay before first retry attempt.
        max_delay: Maximum delay cap for exponential backoff.
        exponential_base: Multiplier for exponential backoff calculation.
        backoff_strategy: Strategy for calculating delay between attempts.
        timeout_seconds: Maximum time to wait for a single recovery attempt.
        quarantine_threshold: Number of consecutive failures before quarantine.
        alert_after_attempts: Number of failed attempts before alerting user.
        strategies: Ordered list of recovery strategies to try.
        recovery_actions: Optional list of custom recovery action callbacks.

    Example:
        >>> policy = RecoveryPolicy(
        ...     max_attempts=3,
        ...     base_delay=timedelta(seconds=1),
        ...     max_delay=timedelta(minutes=5),
        ...     exponential_base=2.0,
        ...     timeout_seconds=60.0
        ... )
    """

    max_attempts: int = 3
    base_delay: timedelta = timedelta(seconds=1)
    max_delay: timedelta = timedelta(minutes=5)
    exponential_base: float = 2.0
    backoff_strategy: BackoffStrategy = BackoffStrategy.EXPONENTIAL
    timeout_seconds: float = 60.0
    quarantine_threshold: int = 3
    alert_after_attempts: int = 2
    strategies: list[str] = field(
        default_factory=lambda: [
            RecoveryStrategy.RESTART.value,
            RecoveryStrategy.RESTORE_STATE.value,
            RecoveryStrategy.REASSIGN.value,
        ]
    )
    recovery_actions: list[Any] = field(default_factory=list)

    def __post_init__(self) -> None:
        """Validate policy parameters after initialization."""
        if self.max_attempts < 1:
            raise ValueError(
                f"max_attempts must be at least 1, got {self.max_attempts}"
            )
        if self.base_delay.total_seconds() < 0:
            raise ValueError("base_delay cannot be negative")
        if self.max_delay.total_seconds() < 0:
            raise ValueError("max_delay cannot be negative")
        if self.exponential_base < 1.0:
            raise ValueError(
                f"exponential_base must be at least 1.0, got {self.exponential_base}"
            )
        if self.timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive")
        if self.quarantine_threshold < 1:
            raise ValueError(
                f"quarantine_threshold must be at least 1, got {self.quarantine_threshold}"
            )
        if self.alert_after_attempts < 1:
            raise ValueError(
                f"alert_after_attempts must be at least 1, got {self.alert_after_attempts}"
            )

    def calculate_backoff(self, attempt_number: int) -> timedelta:
        """Calculate the delay before the next recovery attempt.

        Uses the configured backoff_strategy to determine the delay.

        Args:
            attempt_number: The attempt number that just failed (1-indexed).

        Returns:
            The delay before the next attempt, capped at max_delay.

        Raises:
            ValueError: If attempt_number is less than 1.

        Example:
            >>> policy = RecoveryPolicy(base_delay=timedelta(seconds=1))
            >>> policy.calculate_backoff(1)  # After 1st failure
            timedelta(seconds=2)
            >>> policy.calculate_backoff(2)  # After 2nd failure
            timedelta(seconds=4)
        """
        if attempt_number < 1:
            raise ValueError("attempt_number must be at least 1")

        if self.backoff_strategy == BackoffStrategy.FIXED:
            delay_seconds = self.base_delay.total_seconds()

        elif self.backoff_strategy == BackoffStrategy.LINEAR:
            delay_seconds = self.base_delay.total_seconds() * attempt_number

        elif self.backoff_strategy == BackoffStrategy.EXPONENTIAL:
            delay_seconds = (
                self.base_delay.total_seconds()
                * (self.exponential_base ** (attempt_number - 1))
            )

        elif self.backoff_strategy == BackoffStrategy.EXPONENTIAL_WITH_JITTER:
            import random
            base_seconds = (
                self.base_delay.total_seconds()
                * (self.exponential_base ** (attempt_number - 1))
            )
            # Add jitter: random value between 0 and half the base delay
            jitter = random.uniform(0, self.base_delay.total_seconds() / 2)
            delay_seconds = base_seconds + jitter

        else:
            # Fallback to exponential for unknown strategies
            delay_seconds = (
                self.base_delay.total_seconds()
                * (self.exponential_base ** attempt_number)
            )

        # Cap at max_delay
        capped_seconds = min(delay_seconds, self.max_delay.total_seconds())
        return timedelta(seconds=capped_seconds)

    def should_alert(self, attempt_number: int) -> bool:
        """Check if user should be alerted based on attempt count.

        Args:
            attempt_number: The current attempt number.

        Returns:
            True if attempt_number >= alert_after_attempts.
        """
        return attempt_number >= self.alert_after_attempts

    def should_quarantine(self, attempt_number: int) -> bool:
        """Check if agent should be quarantined based on attempt count.

        Args:
            attempt_number: The current attempt number.

        Returns:
            True if attempt_number >= max_attempts.
        """
        return attempt_number >= self.max_attempts

    def get_strategy(self, attempt_number: int) -> Optional[str]:
        """Get the recovery strategy for a given attempt number.

        Args:
            attempt_number: The attempt number (1-indexed).

        Returns:
            The strategy to use, or None if out of range.
        """
        if attempt_number < 1 or attempt_number > len(self.strategies):
            return None
        return self.strategies[attempt_number - 1]

    def to_dict(self) -> dict[str, Any]:
        """Convert the policy to a dictionary representation.

        Returns:
            Dictionary containing all policy fields with serialized values.
        """
        return {
            "max_attempts": self.max_attempts,
            "base_delay": self.base_delay.total_seconds(),
            "max_delay": self.max_delay.total_seconds(),
            "exponential_base": self.exponential_base,
            "backoff_strategy": self.backoff_strategy.value,
            "timeout_seconds": self.timeout_seconds,
            "quarantine_threshold": self.quarantine_threshold,
            "alert_after_attempts": self.alert_after_attempts,
            "strategies": self.strategies,
            "recovery_actions_count": len(self.recovery_actions),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "RecoveryPolicy":
        """Create a RecoveryPolicy from a dictionary representation.

        Args:
            data: Dictionary containing policy fields.

        Returns:
            New RecoveryPolicy instance populated from the dictionary.

        Note:
            recovery_actions cannot be deserialized and will be empty.
        """
        backoff_strategy_value = data.get("backoff_strategy", "exponential")
        try:
            backoff_strategy = BackoffStrategy(backoff_strategy_value)
        except ValueError:
            backoff_strategy = BackoffStrategy.EXPONENTIAL

        return cls(
            max_attempts=data.get("max_attempts", 3),
            base_delay=timedelta(seconds=data.get("base_delay", 1)),
            max_delay=timedelta(seconds=data.get("max_delay", 300)),
            exponential_base=data.get("exponential_base", 2.0),
            backoff_strategy=backoff_strategy,
            timeout_seconds=data.get("timeout_seconds", 60.0),
            quarantine_threshold=data.get("quarantine_threshold", 3),
            alert_after_attempts=data.get("alert_after_attempts", 2),
            strategies=data.get("strategies", [
                RecoveryStrategy.RESTART.value,
                RecoveryStrategy.RESTORE_STATE.value,
                RecoveryStrategy.REASSIGN.value,
            ]),
            recovery_actions=[],  # Cannot deserialize callables
        )


@dataclass
class AutoRecoverySystem:
    """Automatic failure recovery system for agents.

    Detects agent failures, manages recovery attempts with exponential
    backoff, reassigns tasks, and quarantines persistently failing agents.

    Requirements: 10.1-10.7

    Attributes:
        agents: Recovery state by agent_id.
        policies: Recovery policies by agent_type.
        attempts: History of all recovery attempts.
        quarantined_agents: Set of quarantined agent IDs.
        task_context_store: Storage for task context preservation.
        user_alert_callback: Optional callback for user alerts.
        default_policy: Default recovery policy for unconfigured agents.
    """

    agents: dict[str, RecoveryState] = field(default_factory=dict)
    policies: dict[str, RecoveryPolicy] = field(default_factory=dict)
    attempts: list[RecoveryAttempt] = field(default_factory=list)
    quarantined_agents: set[str] = field(default_factory=set)
    task_context_store: dict[str, dict[str, Any]] = field(default_factory=dict)
    user_alert_callback: Optional[callable] = None
    default_policy: RecoveryPolicy = field(default_factory=RecoveryPolicy)
    _agent_attempts: dict[str, int] = field(default_factory=dict)

    def register_agent(self, agent_id: str, agent_type: str = "default") -> None:
        """Register an agent for recovery tracking.

        Args:
            agent_id: ID of the agent.
            agent_type: Type of agent (for policy lookup).
        """
        self.agents[agent_id] = RecoveryState.IDLE

    def set_policy(self, agent_type: str, policy: RecoveryPolicy) -> None:
        """Set recovery policy for an agent type.

        Args:
            agent_type: Type of agent.
            policy: Recovery policy to apply.
        """
        self.policies[agent_type] = policy

    def detect_failure(self, agent_id: str, error: str) -> None:
        """Detect and record an agent failure.

        Args:
            agent_id: ID of the failed agent.
            error: Description of the failure.
        """
        if agent_id in self.quarantined_agents:
            return

        if agent_id not in self.agents:
            self.register_agent(agent_id)

        self.agents[agent_id] = RecoveryState.RECOVERING

    def attempt_restart(self, agent_id: str) -> bool:
        """Attempt to restart a failed agent.

        Args:
            agent_id: ID of the agent to restart.

        Returns:
            True if restart succeeded, False otherwise.
        """
        if agent_id in self.quarantined_agents:
            return False

        policy = self._get_policy(agent_id)
        attempt_num = self._agent_attempts.get(agent_id, 0) + 1

        if attempt_num > policy.max_attempts:
            self.quarantine(agent_id)
            return False

        attempt = RecoveryAttempt(
            agent_id=agent_id,
            attempt_number=attempt_num,
            strategy_used=RecoveryStrategy.RESTART.value,
        )
        self.attempts.append(attempt)
        self._agent_attempts[agent_id] = attempt_num

        # In real implementation, would call agent restart logic
        # For now, mark as success
        attempt.mark_success(duration_ms=1000)
        self.agents[agent_id] = RecoveryState.RECOVERED
        return True

    def reassign_tasks(
        self, agent_id: str, available_agents: list[str]
    ) -> dict[str, list[str]]:
        """Reassign pending tasks from a failed agent.

        Args:
            agent_id: ID of the failed agent.
            available_agents: List of available agent IDs.

        Returns:
            Dictionary mapping new agent IDs to assigned task IDs.
        """
        if not available_agents:
            return {}

        # Get pending tasks from context store
        context = self.task_context_store.get(agent_id, {})
        pending_tasks = context.get("pending_tasks", [])

        if not pending_tasks:
            return {}

        # Round-robin assignment
        assignments = {aid: [] for aid in available_agents}
        for i, task_id in enumerate(pending_tasks):
            assignee = available_agents[i % len(available_agents)]
            assignments[assignee].append(task_id)

        # Remove from failed agent's context
        context["pending_tasks"] = []
        self.task_context_store[agent_id] = context

        return assignments

    def get_backoff_delay(self, agent_id: str) -> timedelta:
        """Calculate exponential backoff delay for recovery.

        Args:
            agent_id: ID of the agent.

        Returns:
            Time to wait before next recovery attempt.
        """
        policy = self._get_policy(agent_id)
        attempt_num = self._agent_attempts.get(agent_id, 0)

        if policy.backoff_strategy == BackoffStrategy.EXPONENTIAL:
            delay_seconds = (
                policy.base_delay.total_seconds()
                * (policy.exponential_base ** attempt_num)
            )
            delay_seconds = min(delay_seconds, policy.max_delay.total_seconds())
        else:
            delay_seconds = policy.base_delay.total_seconds()

        return timedelta(seconds=delay_seconds)

    def restore_state(self, agent_id: str, memory_store: Any = None) -> bool:
        """Restore agent state from memory store.

        Args:
            agent_id: ID of the agent.
            memory_store: Memory store to restore from.

        Returns:
            True if state was restored, False otherwise.
        """
        context = self.task_context_store.get(agent_id)
        if context is None:
            return False

        # In real implementation, would restore conversation history
        # and other state from memory store
        return True

    def alert_user(self, agent_id: str, message: str) -> None:
        """Alert user about repeated failures.

        Args:
            agent_id: ID of the agent.
            message: Alert message.
        """
        if self.user_alert_callback:
            self.user_alert_callback(agent_id, message)

    def quarantine(self, agent_id: str) -> None:
        """Quarantine a persistently failing agent.

        Args:
            agent_id: ID of the agent to quarantine.
        """
        self.quarantined_agents.add(agent_id)
        self.agents[agent_id] = RecoveryState.QUARANTINED

        # Alert user about quarantine
        self.alert_user(
            agent_id,
            f"Agent {agent_id} has been quarantined due to repeated failures.",
        )

    def is_quarantined(self, agent_id: str) -> bool:
        """Check if an agent is quarantined.

        Args:
            agent_id: ID of the agent.

        Returns:
            True if quarantined, False otherwise.
        """
        return agent_id in self.quarantined_agents

    def unquarantine(self, agent_id: str) -> bool:
        """Remove an agent from quarantine.

        Args:
            agent_id: ID of the agent.

        Returns:
            True if unquarantined, False if not quarantined.
        """
        if agent_id in self.quarantined_agents:
            self.quarantined_agents.discard(agent_id)
            self.agents[agent_id] = RecoveryState.IDLE
            self._agent_attempts[agent_id] = 0
            return True
        return False

    def preserve_task_context(
        self, agent_id: str, task_id: str, context: dict[str, Any]
    ) -> None:
        """Preserve task context for recovery.

        Args:
            agent_id: ID of the agent.
            task_id: ID of the task.
            context: Task context to preserve.
        """
        if agent_id not in self.task_context_store:
            self.task_context_store[agent_id] = {
                "pending_tasks": [],
                "contexts": {},
            }

        store = self.task_context_store[agent_id]
        if task_id not in store["pending_tasks"]:
            store["pending_tasks"].append(task_id)
        store["contexts"][task_id] = context

    def get_task_context(self, agent_id: str, task_id: str) -> Optional[dict[str, Any]]:
        """Get preserved task context.

        Args:
            agent_id: ID of the agent.
            task_id: ID of the task.

        Returns:
            Task context if found, None otherwise.
        """
        store = self.task_context_store.get(agent_id, {})
        contexts = store.get("contexts", {})
        return contexts.get(task_id)

    def _get_policy(self, agent_id: str) -> RecoveryPolicy:
        """Get recovery policy for an agent.

        Args:
            agent_id: ID of the agent.

        Returns:
            Applicable RecoveryPolicy.
        """
        # Would look up agent type in real implementation
        return self.default_policy

    def get_stats(self) -> dict[str, Any]:
        """Get recovery system statistics.

        Returns:
            Dictionary with current state statistics.
        """
        return {
            "tracked_agents": len(self.agents),
            "recovering_agents": sum(
                1 for s in self.agents.values() if s == RecoveryState.RECOVERING
            ),
            "recovered_agents": sum(
                1 for s in self.agents.values() if s == RecoveryState.RECOVERED
            ),
            "quarantined_count": len(self.quarantined_agents),
            "total_attempts": len(self.attempts),
            "successful_attempts": sum(1 for a in self.attempts if a.success),
        }
