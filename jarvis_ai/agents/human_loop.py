"""
Human-in-the-loop checkpoint management for agent orchestration.

This module provides components for managing human approval checkpoints
in multi-agent workflows, allowing users to review and approve critical decisions.
"""

from enum import Enum


class CheckpointDecision(str, Enum):
    """
    Possible human decisions at a checkpoint.
    
    Attributes:
        APPROVED: The user approved the action, task execution continues.
        REJECTED: The user rejected the action, task is cancelled.
        TIMEOUT: The approval request timed out, default action is applied.
        MODIFIED: The user modified the proposed action before approval.
    
    Requirements: 26.3, 26.4, 26.6
    """
    
    APPROVED = "approved"
    REJECTED = "rejected"
    TIMEOUT = "timeout"
    MODIFIED = "modified"

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Optional, Callable
import asyncio
import uuid


@dataclass
class Checkpoint:
    """A human approval checkpoint.
    
    Represents a point in agent execution where human approval
    is required before proceeding.
    
    Attributes:
        checkpoint_id: Unique identifier for this checkpoint.
        agent_id: ID of the agent that created the checkpoint.
        task: Description of the task requiring approval.
        context: Additional context for the decision.
        options: List of available options for the human to choose from.
        created_at: When the checkpoint was created.
        deadline: When the checkpoint expires (default 5 minutes).
        decision: The human's decision (None until decided).
        response: Additional response data from the human.
    
    Requirements: 26.1, 26.2
    """
    
    checkpoint_id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    agent_id: str = ""
    task: str = ""
    context: dict[str, Any] = field(default_factory=dict)
    options: list[str] = field(default_factory=list)
    created_at: datetime = field(default_factory=datetime.now)
    deadline: Optional[datetime] = None
    decision: Optional[CheckpointDecision] = None
    response: Any = None
    
    def is_expired(self) -> bool:
        """Check if the checkpoint has expired.
        
        Returns:
            True if deadline has passed, False otherwise.
        """
        if self.deadline is None:
            return False
        return datetime.now() > self.deadline
    
    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary representation."""
        return {
            "checkpoint_id": self.checkpoint_id,
            "agent_id": self.agent_id,
            "task": self.task,
            "context": self.context,
            "options": self.options,
            "created_at": self.created_at.isoformat(),
            "deadline": self.deadline.isoformat() if self.deadline else None,
            "decision": self.decision.value if self.decision else None,
            "response": self.response,
        }


class HumanLoopManager:
    """Manages human-in-the-loop checkpoints for critical decisions.
    
    Creates and manages approval checkpoints where human intervention
    is required before proceeding with sensitive operations.
    
    Attributes:
        DEFAULT_TIMEOUT: Default checkpoint timeout (default 5 minutes).
    
    Requirements: 26.1, 26.2, 26.3, 26.4, 26.5, 26.6
    """
    
    DEFAULT_TIMEOUT: timedelta = timedelta(minutes=5)
    
    def __init__(self) -> None:
        """Initialize the human loop manager."""
        self._checkpoints: dict[str, Checkpoint] = {}
        self._pending_futures: dict[str, asyncio.Future] = {}
        self._decision_log: list[Checkpoint] = []
    
    def meets_checkpoint_criteria(
        self,
        task: str,
        context: dict[str, Any]
    ) -> bool:
        """Determine if a task requires human approval.
        
        Checks if the task meets criteria for requiring a checkpoint
        based on task characteristics and context.
        
        Args:
            task: The task description.
            context: Additional context about the task.
            
        Returns:
            True if checkpoint is required, False otherwise.
        """
        # Check for sensitive operations
        sensitive_keywords = [
            "delete", "remove", "drop", "execute", "deploy",
            "production", "credential", "password", "secret",
            "payment", "transaction", "send", "email"
        ]
        
        task_lower = task.lower()
        if any(keyword in task_lower for keyword in sensitive_keywords):
            return True
        
        # Check context for risk indicators
        if context.get("risk_level") == "high":
            return True
        
        if context.get("requires_confirmation", False):
            return True
        
        if context.get("affects_production", False):
            return True
        
        return False
    
    async def create_checkpoint(
        self,
        agent_id: str,
        task: str,
        context: dict[str, Any],
        options: list[str],
        timeout: timedelta = DEFAULT_TIMEOUT
    ) -> Checkpoint:
        """Create a new human approval checkpoint.
        
        Creates a checkpoint and waits for human decision.
        
        Args:
            agent_id: ID of the agent requesting approval.
            task: Description of the task requiring approval.
            context: Additional context for the decision.
            options: List of options for the human to choose from.
            timeout: Maximum time to wait for a decision.
            
        Returns:
            The created Checkpoint instance.
        """
        checkpoint = Checkpoint(
            agent_id=agent_id,
            task=task,
            context=context,
            options=options,
            deadline=datetime.now() + timeout,
        )
        
        self._checkpoints[checkpoint.checkpoint_id] = checkpoint
        
        # Present to user
        await self.present_to_user(checkpoint)
        
        return checkpoint
    
    async def present_to_user(
        self,
        checkpoint: Checkpoint
    ) -> None:
        """Present checkpoint to the user for decision.
        
        In a real implementation, this would send the checkpoint
        to the user interface for display.
        
        Args:
            checkpoint: The checkpoint to present.
        """
        # This is a placeholder - in real implementation, this would
        # integrate with the UI/notification system
        pass
    
    async def await_decision(
        self,
        checkpoint_id: str
    ) -> CheckpointDecision:
        """Wait for a human decision on a checkpoint.
        
        Blocks until a decision is made or the checkpoint expires.
        
        Args:
            checkpoint_id: ID of the checkpoint to wait for.
            
        Returns:
            The CheckpointDecision that was made.
        """
        checkpoint = self._checkpoints.get(checkpoint_id)
        if checkpoint is None:
            return CheckpointDecision.REJECTED
        
        # Create future for this checkpoint if not exists
        if checkpoint_id not in self._pending_futures:
            loop = asyncio.get_event_loop()
            self._pending_futures[checkpoint_id] = loop.create_future()
        
        future = self._pending_futures[checkpoint_id]
        
        try:
            # Wait for decision with timeout
            timeout = (checkpoint.deadline - datetime.now()).total_seconds() if checkpoint.deadline else 300
            decision = await asyncio.wait_for(future, timeout=max(1, timeout))
            return decision
        except asyncio.TimeoutError:
            # Apply default action on timeout
            decision = self.apply_default_action(checkpoint)
            checkpoint.decision = decision
            return decision
    
    def submit_decision(
        self,
        checkpoint_id: str,
        decision: CheckpointDecision,
        response: Any = None
    ) -> bool:
        """Submit a decision for a pending checkpoint.
        
        Called by the user interface when a decision is made.
        
        Args:
            checkpoint_id: ID of the checkpoint.
            decision: The decision that was made.
            response: Optional additional response data.
            
        Returns:
            True if decision was recorded, False if checkpoint not found.
        """
        checkpoint = self._checkpoints.get(checkpoint_id)
        if checkpoint is None:
            return False
        
        checkpoint.decision = decision
        checkpoint.response = response
        
        # Complete the future if waiting
        future = self._pending_futures.get(checkpoint_id)
        if future and not future.done():
            future.set_result(decision)
        
        # Log the decision
        self.log_decision(checkpoint)
        
        return True
    
    async def resume_execution(
        self,
        checkpoint: Checkpoint
    ) -> None:
        """Resume execution after checkpoint decision.
        
        Called after a checkpoint is approved or modified.
        
        Args:
            checkpoint: The resolved checkpoint.
        """
        # This is a placeholder - in real implementation, this would
        # signal the agent to continue execution
        pass
    
    async def cancel_task(
        self,
        checkpoint: Checkpoint
    ) -> None:
        """Cancel the task associated with a rejected checkpoint.
        
        Args:
            checkpoint: The rejected checkpoint.
        """
        # This is a placeholder - in real implementation, this would
        # signal the agent to cancel the task
        pass
    
    def apply_default_action(
        self,
        checkpoint: Checkpoint
    ) -> CheckpointDecision:
        """Apply default action when checkpoint times out.
        
        Default action is REJECTED for safety.
        
        Args:
            checkpoint: The expired checkpoint.
            
        Returns:
            The default CheckpointDecision (REJECTED).
        """
        return CheckpointDecision.TIMEOUT
    
    def log_decision(
        self,
        checkpoint: Checkpoint
    ) -> None:
        """Log a checkpoint decision for audit.
        
        Args:
            checkpoint: The checkpoint to log.
        """
        self._decision_log.append(checkpoint)
    
    def get_decision_history(
        self,
        agent_id: Optional[str] = None
    ) -> list[Checkpoint]:
        """Get history of checkpoint decisions.
        
        Args:
            agent_id: Optional agent ID to filter by.
            
        Returns:
            List of Checkpoint instances.
        """
        if agent_id:
            return [c for c in self._decision_log if c.agent_id == agent_id]
        return self._decision_log.copy()
    
    def get_pending_checkpoints(self) -> list[Checkpoint]:
        """Get all pending (undecided) checkpoints.
        
        Returns:
            List of pending Checkpoint instances.
        """
        return [
            c for c in self._checkpoints.values()
            if c.decision is None and not c.is_expired()
        ]

