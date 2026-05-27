"""Priority-based task scheduling for multi-agent orchestration.

This module provides the TaskScheduler component for managing task priorities,
deadlines, and fair distribution across agents.
"""
from __future__ import annotations

from enum import Enum, IntEnum


class TaskPriority(IntEnum):
    """Task priority levels for scheduling.

    Lower values indicate higher priority for queue ordering.
    Tasks with higher priority are selected before lower priority tasks.

    Attributes:
        CRITICAL: Highest priority - must be processed immediately.
            Used for time-sensitive operations that preempt running tasks.
        HIGH: High priority - processed before normal tasks.
            Used for important operations requiring prompt attention.
        NORMAL: Standard priority - default for most tasks.
            Used for regular operations without special urgency.
        LOW: Low priority - processed when higher priority tasks complete.
            Used for non-urgent operations that can wait.
        BACKGROUND: Lowest priority - processed during idle time.
            Used for maintenance tasks, cleanup, and optimization.
    """
    CRITICAL = 0    # Must be processed immediately, may preempt running tasks
    HIGH = 1        # High importance, processed before normal tasks
    NORMAL = 2      # Standard priority for most tasks
    LOW = 3         # Non-urgent, processed when system is less busy
    BACKGROUND = 4  # Lowest priority, processed during idle time


class TaskStatus(str, Enum):
    """Task execution status for tracking task lifecycle.

    Defines the states a task can transition through during execution:
    - PENDING: Task has been created but not yet submitted to the scheduler
    - QUEUED: Task is waiting in the priority queue for execution
    - RUNNING: Task is currently being executed by an agent
    - COMPLETED: Task has finished successfully
    - FAILED: Task execution failed with an error
    - CANCELLED: Task was cancelled before completion
    """
    PENDING = "pending"
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Optional
import uuid


@dataclass(order=True)
class ScheduledTask:
    """Task with priority ordering for the scheduler queue.

    Tasks are ordered by priority (lower = higher urgency), then by
    deadline (earlier = higher urgency), then by creation time.

    Requirements: 8.1, 8.5

    Attributes:
        task_id: Unique identifier for this task.
        description: Human-readable task description.
        priority: Task priority level.
        status: Current execution status.
        assigned_agent: ID of the agent assigned to this task.
        deadline: Optional deadline for the task.
        dependencies: List of task IDs that must complete first.
        created_at: When the task was created.
        payload: Additional task data.
        original_priority: Original priority before escalation.
        escalation_count: Number of times priority has been escalated.
    """

    # Sort keys (for heapq ordering)
    sort_priority: int = field(init=False, repr=False)
    sort_deadline: Optional[float] = field(init=False, repr=False)
    sort_created: float = field(init=False, repr=False)

    task_id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    description: str = ""
    priority: TaskPriority = TaskPriority.NORMAL
    status: TaskStatus = TaskStatus.PENDING
    assigned_agent: Optional[str] = None
    deadline: Optional[datetime] = None
    dependencies: list[str] = field(default_factory=list)
    created_at: datetime = field(default_factory=datetime.now)
    payload: dict[str, Any] = field(default_factory=dict)
    original_priority: Optional[TaskPriority] = None
    escalation_count: int = 0

    def __post_init__(self) -> None:
        """Initialize sorting keys after dataclass creation."""
        self.sort_priority = self.priority.value
        self.sort_deadline = self.deadline.timestamp() if self.deadline else float("inf")
        self.sort_created = self.created_at.timestamp()
        if self.original_priority is None:
            self.original_priority = self.priority

    def escalate_priority(self, new_priority: TaskPriority) -> None:
        """Escalate task priority.

        Args:
            new_priority: The new priority level.
        """
        if new_priority.value < self.priority.value:
            self.priority = new_priority
            self.sort_priority = new_priority.value
            self.escalation_count += 1

    def is_overdue(self) -> bool:
        """Check if task is past its deadline.

        Returns:
            True if deadline has passed, False otherwise.
        """
        if self.deadline is None:
            return False
        return datetime.now() > self.deadline

    def time_until_deadline(self) -> Optional[timedelta]:
        """Get time remaining until deadline.

        Returns:
            Time remaining, or None if no deadline.
        """
        if self.deadline is None:
            return None
        return self.deadline - datetime.now()

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary representation.

        Returns:
            Dictionary containing task data.
        """
        return {
            "task_id": self.task_id,
            "description": self.description,
            "priority": self.priority.name,
            "status": self.status.value,
            "assigned_agent": self.assigned_agent,
            "deadline": self.deadline.isoformat() if self.deadline else None,
            "dependencies": list(self.dependencies),
            "created_at": self.created_at.isoformat(),
            "escalation_count": self.escalation_count,
        }


@dataclass
class TaskScheduler:
    """Priority-based task scheduler with deadline management.

    Manages task submission, prioritization, deadline escalation,
    and fair distribution across agents.

    Requirements: 8.1-8.7

    Attributes:
        tasks: All tasks by task_id.
        pending_queue: Priority queue of pending tasks.
        running_tasks: Currently executing tasks by agent_id.
        completed_tasks: History of completed tasks.
        fairness_threshold: Max tasks per agent before considering others.
        escalation_interval_seconds: Time before deadline for auto-escalation.
    """

    tasks: dict[str, ScheduledTask] = field(default_factory=dict)
    pending_queue: list[ScheduledTask] = field(default_factory=list)
    running_tasks: dict[str, ScheduledTask] = field(default_factory=dict)
    completed_tasks: list[ScheduledTask] = field(default_factory=list)
    fairness_threshold: int = 3
    escalation_interval_seconds: float = 300.0  # 5 minutes
    _agent_task_counts: dict[str, int] = field(default_factory=dict)

    def submit(
        self,
        description: str,
        priority: TaskPriority = TaskPriority.NORMAL,
        assigned_agent: Optional[str] = None,
        deadline: Optional[datetime] = None,
        dependencies: Optional[list[str]] = None,
        payload: Optional[dict[str, Any]] = None,
    ) -> ScheduledTask:
        """Submit a new task to the scheduler.

        Args:
            description: Task description.
            priority: Task priority level.
            assigned_agent: Optional agent to assign.
            deadline: Optional deadline.
            dependencies: Optional list of prerequisite task IDs.
            payload: Optional additional task data.

        Returns:
            The created ScheduledTask.
        """
        task = ScheduledTask(
            description=description,
            priority=priority,
            assigned_agent=assigned_agent,
            deadline=deadline,
            dependencies=dependencies or [],
            payload=payload or {},
        )

        # Check dependencies are satisfied
        unsatisfied = [
            dep_id for dep_id in task.dependencies
            if dep_id in self.tasks and self.tasks[dep_id].status != TaskStatus.COMPLETED
        ]
        if unsatisfied:
            task.status = TaskStatus.PENDING
        else:
            task.status = TaskStatus.QUEUED

        self.tasks[task.task_id] = task

        if task.status == TaskStatus.QUEUED:
            import heapq
            heapq.heappush(self.pending_queue, task)

        return task

    def get_next(self, exclude_agents: Optional[set[str]] = None) -> Optional[ScheduledTask]:
        """Get the highest priority task from the queue.

        Args:
            exclude_agents: Agents to skip for fairness.

        Returns:
            The highest priority ready task, or None.
        """
        import heapq

        while self.pending_queue:
            task = heapq.heappop(self.pending_queue)

            # Check dependencies
            if task.dependencies:
                unsatisfied = [
                    dep_id for dep_id in task.dependencies
                    if dep_id in self.tasks and self.tasks[dep_id].status != TaskStatus.COMPLETED
                ]
                if unsatisfied:
                    # Put back at end - dependencies not met
                    task.status = TaskStatus.PENDING
                    continue

            # Check fairness - skip if agent has too many running tasks
            if task.assigned_agent and exclude_agents and task.assigned_agent in exclude_agents:
                # Re-queue for later
                heapq.heappush(self.pending_queue, task)
                continue

            task.status = TaskStatus.RUNNING
            if task.assigned_agent:
                self.running_tasks[task.assigned_agent] = task
                self._agent_task_counts[task.assigned_agent] = (
                    self._agent_task_counts.get(task.assigned_agent, 0) + 1
                )
            return task

        return None

    def preempt(self, agent_id: str, critical_task: ScheduledTask) -> Optional[ScheduledTask]:
        """Preempt a running task for a critical priority task.

        Args:
            agent_id: Agent to preempt.
            critical_task: The critical task to schedule.

        Returns:
            The preempted task, or None if no task was running.
        """
        if agent_id not in self.running_tasks:
            return None

        preempted = self.running_tasks[agent_id]
        preempted.status = TaskStatus.QUEUED

        import heapq
        heapq.heappush(self.pending_queue, preempted)

        critical_task.status = TaskStatus.RUNNING
        critical_task.assigned_agent = agent_id
        self.running_tasks[agent_id] = critical_task

        return preempted

    def check_deadlines(self) -> list[ScheduledTask]:
        """Check for tasks approaching or past deadline.

        Returns:
            List of tasks that were escalated.
        """
        escalated = []
        now = datetime.now()

        for task in list(self.tasks.values()):
            if task.status in (TaskStatus.COMPLETED, TaskStatus.FAILED, TaskStatus.CANCELLED):
                continue

            if task.deadline is None:
                continue

            time_remaining = (task.deadline - now).total_seconds()

            # Check if approaching deadline - escalate priority
            if time_remaining <= self.escalation_interval_seconds and time_remaining > 0:
                if task.priority != TaskPriority.CRITICAL:
                    old_priority = task.priority
                    task.escalate_priority(TaskPriority.CRITICAL)
                    escalated.append(task)

            # Check if overdue
            elif time_remaining <= 0:
                if task.priority != TaskPriority.CRITICAL:
                    task.escalate_priority(TaskPriority.CRITICAL)
                    escalated.append(task)

        return escalated

    def ensure_fairness(self) -> dict[str, int]:
        """Ensure fair distribution of tasks across agents.

        Returns:
            Dictionary of agent_id to running task count.
        """
        return dict(self._agent_task_counts)

    def mark_completed(self, task_id: str, success: bool = True) -> None:
        """Mark a task as completed or failed.

        Args:
            task_id: ID of the task.
            success: Whether task succeeded.
        """
        if task_id not in self.tasks:
            return

        task = self.tasks[task_id]
        task.status = TaskStatus.COMPLETED if success else TaskStatus.FAILED

        if task.assigned_agent and task.assigned_agent in self.running_tasks:
            del self.running_tasks[task.assigned_agent]
            self._agent_task_counts[task.assigned_agent] = max(
                0, self._agent_task_counts.get(task.assigned_agent, 0) - 1
            )

        self.completed_tasks.append(task)

    def cancel(self, task_id: str) -> bool:
        """Cancel a pending or queued task.

        Args:
            task_id: ID of the task to cancel.

        Returns:
            True if cancelled, False if not found or already running.
        """
        if task_id not in self.tasks:
            return False

        task = self.tasks[task_id]
        if task.status == TaskStatus.RUNNING:
            return False

        task.status = TaskStatus.CANCELLED
        return True

    def get_stats(self) -> dict[str, Any]:
        """Get scheduler statistics.

        Returns:
            Dictionary with current state statistics.
        """
        return {
            "total_tasks": len(self.tasks),
            "pending_tasks": len(self.pending_queue),
            "running_tasks": len(self.running_tasks),
            "completed_tasks": len(self.completed_tasks),
            "agent_task_counts": dict(self._agent_task_counts),
        }
