"""Tool usage pattern learning for agent optimization.

This module provides pattern learning capabilities to identify optimal
tool sequences, flag problematic patterns, and suggest tools for tasks.

Requirements: 20.1-20.7
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional
import uuid


@dataclass
class ToolSequence:
    """Record of an optimal tool sequence for a task type.

    Tracks the effectiveness of a specific tool sequence for
    accomplishing a particular type of task.

    Requirements: 20.2

    Attributes:
        task_type: Type of task this sequence is optimal for.
        tools: List of tool names in execution order.
        success_rate: Rate of successful completions (0.0-1.0).
        avg_duration_ms: Average execution time in milliseconds.
        sample_count: Number of times this sequence has been used.
        created_at: When this sequence was first recorded.
        last_used_at: When this sequence was last used.
    """

    task_type: str
    tools: list[str] = field(default_factory=list)
    success_rate: float = 0.0
    avg_duration_ms: float = 0.0
    sample_count: int = 0
    created_at: datetime = field(default_factory=datetime.now)
    last_used_at: Optional[datetime] = None
    sequence_id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])

    def record_use(self, success: bool, duration_ms: float) -> None:
        """Record a usage of this sequence.

        Args:
            success: Whether the task succeeded.
            duration_ms: Execution time in milliseconds.
        """
        self.sample_count += 1
        self.last_used_at = datetime.now()

        # Update success rate
        current_rate = self.success_rate
        new_rate = current_rate + ((1.0 if success else 0.0) - current_rate) / self.sample_count
        self.success_rate = new_rate

        # Update average duration
        current_duration = self.avg_duration_ms
        new_duration = current_duration + (duration_ms - current_duration) / self.sample_count
        self.avg_duration_ms = new_duration

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary representation."""
        return {
            "sequence_id": self.sequence_id,
            "task_type": self.task_type,
            "tools": list(self.tools),
            "success_rate": self.success_rate,
            "avg_duration_ms": self.avg_duration_ms,
            "sample_count": self.sample_count,
            "created_at": self.created_at.isoformat(),
            "last_used_at": self.last_used_at.isoformat() if self.last_used_at else None,
        }


@dataclass
class ToolPattern:
    """Learned pattern for tool usage.

    Represents a generalized pattern that can be applied to
    similar tasks.

    Requirements: 20.3

    Attributes:
        pattern_id: Unique identifier for this pattern.
        task_description: Description of tasks this pattern applies to.
        tool_sequence: Sequence of tools to use.
        conditions: Conditions under which this pattern applies.
        effectiveness: Effectiveness score (0.0-1.0).
        created_at: When this pattern was created.
        use_count: Number of times this pattern has been applied.
    """

    pattern_id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    task_description: str = ""
    tool_sequence: list[str] = field(default_factory=list)
    conditions: dict[str, Any] = field(default_factory=dict)
    effectiveness: float = 0.0
    created_at: datetime = field(default_factory=datetime.now)
    use_count: int = 0

    def matches(self, task_description: str, context: dict[str, Any]) -> bool:
        """Check if this pattern matches a task.

        Args:
            task_description: Description of the task.
            context: Task context.

        Returns:
            True if pattern matches, False otherwise.
        """
        # Simple keyword matching for now
        keywords = self.task_description.lower().split()
        task_lower = task_description.lower()
        return any(kw in task_lower for kw in keywords)

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary representation."""
        return {
            "pattern_id": self.pattern_id,
            "task_description": self.task_description,
            "tool_sequence": list(self.tool_sequence),
            "conditions": self.conditions.copy(),
            "effectiveness": self.effectiveness,
            "created_at": self.created_at.isoformat(),
            "use_count": self.use_count,
        }


@dataclass
class ToolUsageLearner:
    """Learns and applies tool usage patterns.

    Records tool usage, identifies optimal sequences, suggests tools
    for tasks, and flags problematic patterns.

    Requirements: 20.1-20.7

    Attributes:
        sequences: Optimal sequences by task_type.
        patterns: Learned patterns.
        usage_history: History of tool usage records.
        error_patterns: Patterns with high error rates.
        error_rate_threshold: Threshold for flagging patterns.
        underutilized_threshold: Threshold for underutilized tools.
    """

    sequences: dict[str, list[ToolSequence]] = field(default_factory=dict)
    patterns: list[ToolPattern] = field(default_factory=list)
    usage_history: list[dict[str, Any]] = field(default_factory=list)
    error_patterns: dict[str, float] = field(default_factory=dict)
    error_rate_threshold: float = 0.3
    underutilized_threshold: int = 5
    _tool_use_counts: dict[str, int] = field(default_factory=dict)

    def record_usage(
        self,
        agent_id: str,
        task_type: str,
        tools: list[str],
        success: bool,
        duration_ms: float = 0.0,
        context: Optional[dict[str, Any]] = None,
    ) -> None:
        """Record a tool usage pattern from agent execution.

        Args:
            agent_id: ID of the agent.
            task_type: Type of task.
            tools: List of tools used in order.
            success: Whether the task succeeded.
            duration_ms: Execution time in milliseconds.
            context: Additional context about the task.
        """
        # Record in history
        record = {
            "agent_id": agent_id,
            "task_type": task_type,
            "tools": list(tools),
            "success": success,
            "duration_ms": duration_ms,
            "context": context or {},
            "timestamp": datetime.now().isoformat(),
        }
        self.usage_history.append(record)

        # Update tool use counts
        for tool in tools:
            self._tool_use_counts[tool] = self._tool_use_counts.get(tool, 0) + 1

        # Find or create sequence
        sequence_key = (task_type, tuple(tools))
        if task_type not in self.sequences:
            self.sequences[task_type] = []

        # Find existing sequence
        existing = None
        for seq in self.sequences[task_type]:
            if seq.tools == tools:
                existing = seq
                break

        if existing:
            existing.record_use(success, duration_ms)
        else:
            new_seq = ToolSequence(
                task_type=task_type,
                tools=list(tools),
                success_rate=1.0 if success else 0.0,
                avg_duration_ms=duration_ms,
                sample_count=1,
            )
            self.sequences[task_type].append(new_seq)

        # Check error pattern
        if not success:
            self._check_error_pattern(task_type, tools)

    def get_optimal_sequence(self, task_type: str) -> Optional[ToolSequence]:
        """Get the optimal tool sequence for a task type.

        Args:
            task_type: Type of task.

        Returns:
            Best ToolSequence if found, None otherwise.
        """
        if task_type not in self.sequences:
            return None

        sequences = self.sequences[task_type]
        if not sequences:
            return None

        # Filter out error patterns and find best
        valid = [
            s for s in sequences
            if s.success_rate >= (1.0 - self.error_rate_threshold)
        ]

        if not valid:
            return None

        # Sort by success rate and sample count
        valid.sort(key=lambda s: (s.success_rate, s.sample_count), reverse=True)
        return valid[0]

    def suggest_tools(
        self, task_description: str, context: Optional[dict[str, Any]] = None
    ) -> list[str]:
        """Suggest tool sequence based on task similarity.

        Args:
            task_description: Description of the task.
            context: Task context.

        Returns:
            List of suggested tools.
        """
        # Check patterns first
        matching_patterns = []
        for pattern in self.patterns:
            if pattern.matches(task_description, context or {}):
                matching_patterns.append(pattern)

        if matching_patterns:
            # Return most effective pattern
            matching_patterns.sort(key=lambda p: p.effectiveness, reverse=True)
            return list(matching_patterns[0].tool_sequence)

        # Fall back to sequences by task type
        task_lower = task_description.lower()

        for task_type, sequences in self.sequences.items():
            if task_type.lower() in task_lower:
                optimal = self.get_optimal_sequence(task_type)
                if optimal:
                    return list(optimal.tools)

        return []

    def flag_error_pattern(self, task_type: str, tools: list[str]) -> bool:
        """Flag a pattern with high error rate.

        Args:
            task_type: Type of task.
            tools: Tool sequence to check.

        Returns:
            True if pattern was flagged, False otherwise.
        """
        if task_type not in self.sequences:
            return False

        for seq in self.sequences[task_type]:
            if seq.tools == tools:
                error_rate = 1.0 - seq.success_rate
                if error_rate >= self.error_rate_threshold:
                    pattern_key = f"{task_type}:{':'.join(tools)}"
                    self.error_patterns[pattern_key] = error_rate
                    return True

        return False

    def _check_error_pattern(self, task_type: str, tools: list[str]) -> None:
        """Check and flag patterns exceeding error threshold.

        Args:
            task_type: Type of task.
            tools: Tool sequence to check.
        """
        for seq in self.sequences.get(task_type, []):
            if seq.tools == tools and seq.sample_count >= 5:
                error_rate = 1.0 - seq.success_rate
                if error_rate >= self.error_rate_threshold:
                    pattern_key = f"{task_type}:{':'.join(tools)}"
                    self.error_patterns[pattern_key] = error_rate

    def find_underutilized_tools(self, all_tools: set[str]) -> list[str]:
        """Identify underutilized tools and suggest use cases.

        Args:
            all_tools: Set of all available tools.

        Returns:
            List of underutilized tool names.
        """
        underutilized = []

        for tool in all_tools:
            use_count = self._tool_use_counts.get(tool, 0)
            if use_count < self.underutilized_threshold:
                underutilized.append(tool)

        return underutilized

    def validate_effectiveness(self, pattern_id: str) -> Optional[float]:
        """Validate pattern effectiveness before recommendation.

        Args:
            pattern_id: ID of the pattern to validate.

        Returns:
            Effectiveness score if found, None otherwise.
        """
        for pattern in self.patterns:
            if pattern.pattern_id == pattern_id:
                return pattern.effectiveness
        return None

    def create_pattern(
        self,
        task_description: str,
        tool_sequence: list[str],
        conditions: Optional[dict[str, Any]] = None,
        effectiveness: float = 0.0,
    ) -> ToolPattern:
        """Create a new tool usage pattern.

        Args:
            task_description: Description of tasks this applies to.
            tool_sequence: Sequence of tools.
            conditions: Conditions for pattern application.
            effectiveness: Initial effectiveness score.

        Returns:
            The created ToolPattern.
        """
        pattern = ToolPattern(
            task_description=task_description,
            tool_sequence=list(tool_sequence),
            conditions=conditions or {},
            effectiveness=effectiveness,
        )
        self.patterns.append(pattern)
        return pattern

    def get_stats(self) -> dict[str, Any]:
        """Get learner statistics.

        Returns:
            Dictionary with current state statistics.
        """
        return {
            "total_sequences": sum(len(s) for s in self.sequences.values()),
            "task_types": len(self.sequences),
            "total_patterns": len(self.patterns),
            "error_patterns": len(self.error_patterns),
            "usage_history_count": len(self.usage_history),
            "tools_used": len(self._tool_use_counts),
        }
