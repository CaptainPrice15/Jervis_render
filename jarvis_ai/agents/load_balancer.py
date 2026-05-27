"""Load balancing strategies for multi-agent task distribution.

This module provides the BalanceStrategy enum for configuring how tasks
are distributed across multiple agents in the orchestration layer.
"""
from __future__ import annotations

from enum import Enum


class BalanceStrategy(str, Enum):
    """Load balancing strategies for distributing tasks across agents.

    Defines how the LoadBalancer selects an agent for task assignment:

    - ROUND_ROBIN: Cycles through available agents in order, ensuring
        even distribution of tasks. Each agent receives tasks in turn,
        regardless of current workload. Simple and predictable, but
        may not account for varying task complexity or agent capacity.

    - LEAST_LOADED: Selects the agent with the lowest current workload.
        Workload is measured by the number of active tasks or resource
        utilization. Optimizes for balanced resource usage and faster
        task completion, but requires real-time workload monitoring.

    - WEIGHTED: Distributes tasks based on agent capability weights.
        Agents with higher weights receive proportionally more tasks.
        Useful when agents have different capacities, specializations,
        or performance characteristics. Requires weight configuration
        per agent type or individual agent instance.
    """
    ROUND_ROBIN = "round_robin"
    LEAST_LOADED = "least_loaded"
    WEIGHTED = "weighted"

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional
import random


@dataclass
class AgentLoad:
    """Current load metrics for an agent.
    
    Tracks the current workload and capacity of an agent
    for load balancing decisions.
    
    Attributes:
        agent_id: Unique identifier for the agent.
        active_tasks: Number of currently active tasks.
        avg_response_time_ms: Average response time in milliseconds.
        capacity: Maximum tasks the agent can handle concurrently.
        last_updated: When this load data was last updated.
    
    Requirements: 34.2
    """
    
    agent_id: str
    active_tasks: int
    avg_response_time_ms: float
    capacity: int
    last_updated: datetime = field(default_factory=datetime.now)
    
    @property
    def load_percentage(self) -> float:
        """Calculate current load as a percentage of capacity.
        
        Returns:
            Load percentage (0.0 to 1.0+), can exceed 1.0 if overloaded.
        """
        return self.active_tasks / max(self.capacity, 1)
    
    @property
    def is_overloaded(self) -> bool:
        """Check if agent is at or above capacity.
        
        Returns:
            True if active tasks >= capacity, False otherwise.
        """
        return self.active_tasks >= self.capacity
    
    @property
    def available_capacity(self) -> int:
        """Get remaining capacity.
        
        Returns:
            Number of additional tasks the agent can handle.
        """
        return max(0, self.capacity - self.active_tasks)
    
    def to_dict(self) -> dict:
        """Convert to dictionary representation."""
        return {
            "agent_id": self.agent_id,
            "active_tasks": self.active_tasks,
            "avg_response_time_ms": self.avg_response_time_ms,
            "capacity": self.capacity,
            "load_percentage": self.load_percentage,
            "last_updated": self.last_updated.isoformat(),
        }


class LoadBalancer:
    """Distributes tasks evenly across agents.
    
    Implements multiple load balancing strategies to optimize
    task distribution and prevent agent overload.
    
    Attributes:
        STARVATION_THRESHOLD: Tasks before checking for starvation (default 10).
    
    Requirements: 34.1, 34.2, 34.3
    """
    
    STARVATION_THRESHOLD: int = 10
    
    def __init__(self, strategy: BalanceStrategy = BalanceStrategy.LEAST_LOADED) -> None:
        """Initialize the load balancer.
        
        Args:
            strategy: The load balancing strategy to use.
        """
        self._strategy = strategy
        self._agent_loads: dict[str, AgentLoad] = {}
        self._round_robin_index: int = 0
        self._agent_weights: dict[str, float] = {}
        self._task_queue: list[tuple[str, int]] = []  # (task, priority)
        self._assignment_history: dict[str, int] = {}  # agent_id -> task_count
    
    def update_load(
        self,
        agent_id: str,
        active_tasks: int,
        avg_response_time_ms: float,
        capacity: int
    ) -> None:
        """Update load information for an agent.
        
        Args:
            agent_id: ID of the agent.
            active_tasks: Current number of active tasks.
            avg_response_time_ms: Average response time in milliseconds.
            capacity: Maximum concurrent task capacity.
        """
        self._agent_loads[agent_id] = AgentLoad(
            agent_id=agent_id,
            active_tasks=active_tasks,
            avg_response_time_ms=avg_response_time_ms,
            capacity=capacity,
        )
    
    def set_weight(
        self,
        agent_id: str,
        weight: float
    ) -> None:
        """Set the weight for an agent (for weighted strategy).
        
        Higher weights receive proportionally more tasks.
        
        Args:
            agent_id: ID of the agent.
            weight: Weight value (should be positive).
        """
        self._agent_weights[agent_id] = max(0.0, weight)
    
    def select_agent(
        self,
        candidates: list[str],
        task_type: Optional[str] = None
    ) -> Optional[str]:
        """Select the best agent for a task.
        
        Uses the configured strategy to select from candidates.
        
        Args:
            candidates: List of candidate agent IDs.
            task_type: Optional task type for specialized selection.
            
        Returns:
            Selected agent ID, or None if no suitable candidate.
        """
        if not candidates:
            return None
        
        # Filter to only agents with load data
        available = [a for a in candidates if a in self._agent_loads]
        
        if not available:
            # Fall back to first candidate if no load data
            return candidates[0] if candidates else None
        
        # Filter out overloaded agents
        not_overloaded = [a for a in available if not self._agent_loads[a].is_overloaded]
        
        if not not_overloaded:
            # All overloaded, select least loaded anyway
            not_overloaded = available
        
        if self._strategy == BalanceStrategy.ROUND_ROBIN:
            return self._round_robin(not_overloaded)
        elif self._strategy == BalanceStrategy.LEAST_LOADED:
            return self._least_loaded(not_overloaded)
        elif self._strategy == BalanceStrategy.WEIGHTED:
            return self._weighted(not_overloaded)
        
        return not_overloaded[0]
    
    def _round_robin(self, candidates: list[str]) -> str:
        """Select agent using round-robin strategy.
        
        Cycles through agents in order for even distribution.
        
        Args:
            candidates: List of candidate agent IDs.
            
        Returns:
            Selected agent ID.
        """
        if not candidates:
            raise ValueError("No candidates available")
        
        selected = candidates[self._round_robin_index % len(candidates)]
        self._round_robin_index += 1
        
        # Track assignment
        self._assignment_history[selected] = self._assignment_history.get(selected, 0) + 1
        
        return selected
    
    def _least_loaded(self, candidates: list[str]) -> str:
        """Select agent with lowest current load.
        
        Args:
            candidates: List of candidate agent IDs.
            
        Returns:
            Selected agent ID.
        """
        if not candidates:
            raise ValueError("No candidates available")
        
        # Sort by load percentage (ascending)
        sorted_candidates = sorted(
            candidates,
            key=lambda a: self._agent_loads[a].load_percentage
        )
        
        selected = sorted_candidates[0]
        
        # Track assignment
        self._assignment_history[selected] = self._assignment_history.get(selected, 0) + 1
        
        return selected
    
    def _weighted(self, candidates: list[str]) -> str:
        """Select agent using weighted random selection.
        
        Agents with higher weights are more likely to be selected.
        
        Args:
            candidates: List of candidate agent IDs.
            
        Returns:
            Selected agent ID.
        """
        if not candidates:
            raise ValueError("No candidates available")
        
        # Get weights for candidates
        weights = [
            self._agent_weights.get(a, 1.0) * (1.0 - self._agent_loads[a].load_percentage)
            for a in candidates
        ]
        
        # Normalize weights
        total_weight = sum(weights)
        if total_weight <= 0:
            # Fall back to least loaded
            return self._least_loaded(candidates)
        
        # Weighted random selection
        r = random.random() * total_weight
        cumulative = 0.0
        
        for i, weight in enumerate(weights):
            cumulative += weight
            if r <= cumulative:
                selected = candidates[i]
                self._assignment_history[selected] = self._assignment_history.get(selected, 0) + 1
                return selected
        
        selected = candidates[-1]
        self._assignment_history[selected] = self._assignment_history.get(selected, 0) + 1
        return selected
    
    def check_overload(
        self,
        agent_id: str
    ) -> bool:
        """Check if an agent is overloaded.
        
        Args:
            agent_id: ID of the agent to check.
            
        Returns:
            True if agent is overloaded, False otherwise.
        """
        if agent_id not in self._agent_loads:
            return False
        
        return self._agent_loads[agent_id].is_overloaded
    
    def queue_task(
        self,
        task: str,
        priority: int = 0
    ) -> None:
        """Queue a task when no agents are available.
        
        Tasks are queued with priority for later assignment.
        
        Args:
            task: Task identifier or description.
            priority: Task priority (higher = more urgent).
        """
        self._task_queue.append((task, priority))
        # Sort by priority (descending)
        self._task_queue.sort(key=lambda x: -x[1])
    
    def get_queued_task(self) -> Optional[str]:
        """Get the highest priority queued task.
        
        Returns:
            Task identifier, or None if queue is empty.
        """
        if self._task_queue:
            task, _ = self._task_queue.pop(0)
            return task
        return None
    
    def prevent_starvation(self) -> None:
        """Prevent starvation of lower-priority tasks.
        
        Implements aging to ensure lower-priority tasks eventually get processed.
        """
        if len(self._task_queue) >= self.STARVATION_THRESHOLD:
            # Increase priority of older tasks
            for i in range(len(self._task_queue)):
                task, priority = self._task_queue[i]
                # Increase priority based on queue position
                age_bonus = (len(self._task_queue) - i) // 10
                self._task_queue[i] = (task, priority + age_bonus)
            
            # Re-sort
            self._task_queue.sort(key=lambda x: -x[1])
    
    def get_metrics(
        self,
        agent_id: str
    ) -> Optional[AgentLoad]:
        """Get load metrics for a specific agent.
        
        Args:
            agent_id: ID of the agent.
            
        Returns:
            AgentLoad instance, or None if agent not tracked.
        """
        return self._agent_loads.get(agent_id)
    
    def get_all_metrics(self) -> dict[str, AgentLoad]:
        """Get load metrics for all tracked agents.
        
        Returns:
            Dictionary mapping agent_id to AgentLoad.
        """
        return self._agent_loads.copy()
    
    def get_assignment_count(self, agent_id: str) -> int:
        """Get the number of tasks assigned to an agent.
        
        Args:
            agent_id: ID of the agent.
            
        Returns:
            Number of tasks assigned since tracking started.
        """
        return self._assignment_history.get(agent_id, 0)
    
    def set_strategy(self, strategy: BalanceStrategy) -> None:
        """Change the load balancing strategy.
        
        Args:
            strategy: The new strategy to use.
        """
        self._strategy = strategy
    
    def get_strategy(self) -> BalanceStrategy:
        """Get the current load balancing strategy.
        
        Returns:
            Current BalanceStrategy.
        """
        return self._strategy
    
    def remove_agent(self, agent_id: str) -> bool:
        """Remove an agent from load tracking.
        
        Args:
            agent_id: ID of the agent to remove.
            
        Returns:
            True if agent was removed, False if not found.
        """
        if agent_id in self._agent_loads:
            del self._agent_loads[agent_id]
            return True
        return False

