"""Hierarchical agent team management for multi-agent orchestration.

This module provides structures for organizing agents in hierarchical teams
with manager-worker relationships, enabling effective management of complex
projects with multiple interdependent agents.

Requirements: 27 - Hierarchical Agent Teams
"""
from __future__ import annotations

from enum import Enum


class TeamRole(str, Enum):
    """Roles that agents can assume within a hierarchical team.

    Defines the hierarchy levels and responsibilities for agents
    participating in team-based task execution.

    Attributes:
        MANAGER: Coordinates worker agents, delegates tasks, monitors
            progress, and handles escalation. Responsible for overall
            team performance and task completion.
        WORKER: Executes assigned tasks, reports progress to manager,
            and collaborates with other workers as needed.
        REVIEWER: Reviews and validates outputs from workers, provides
            feedback, and ensures quality standards are met before
            final delivery.

    Example:
        >>> role = TeamRole.MANAGER
        >>> role.value
        'manager'
        >>> TeamRole("worker")
        <TeamRole.WORKER: 'worker'>
    """

    MANAGER = "manager"
    WORKER = "worker"
    REVIEWER = "reviewer"

    def is_managerial(self) -> bool:
        """Check if this role has managerial responsibilities.

        Returns:
            True if the role is MANAGER, False otherwise.
        """
        return self == TeamRole.MANAGER

    def can_review(self) -> bool:
        """Check if this role can perform reviews.

        Returns:
            True if the role is REVIEWER or MANAGER, False otherwise.
        """
        return self in (TeamRole.REVIEWER, TeamRole.MANAGER)

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional
import logging


@dataclass
class TeamMember:
    """A member of a hierarchical team.
    
    Represents an agent's membership in a team with role,
    level, and reporting relationships.
    
    Attributes:
        agent_id: Unique identifier for the agent.
        role: The agent's role in the team.
        level: Hierarchy level (1 = top/manager level).
        reports_to: ID of the agent this member reports to.
        specialization: The agent's area of specialization.
        promoted_at: When the agent was promoted to current role.
    
    Requirements: 27.2
    """
    
    agent_id: str
    role: TeamRole
    level: int
    reports_to: Optional[str] = None
    specialization: str = ""
    promoted_at: Optional[datetime] = None
    
    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary representation."""
        return {
            "agent_id": self.agent_id,
            "role": self.role.value,
            "level": self.level,
            "reports_to": self.reports_to,
            "specialization": self.specialization,
            "promoted_at": self.promoted_at.isoformat() if self.promoted_at else None,
        }


@dataclass
class TeamMetrics:
    """Performance metrics for a team.
    
    Aggregates key performance indicators for a hierarchical team.
    
    Attributes:
        task_completion_rate: Rate of successful task completion (0.0 to 1.0).
        agent_utilization: Average agent utilization (0.0 to 1.0).
        error_count: Total number of errors encountered.
        avg_response_time_ms: Average response time in milliseconds.
    
    Requirements: 27.3
    """
    
    task_completion_rate: float
    agent_utilization: float
    error_count: int
    avg_response_time_ms: float
    
    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary representation."""
        return {
            "task_completion_rate": self.task_completion_rate,
            "agent_utilization": self.agent_utilization,
            "error_count": self.error_count,
            "avg_response_time_ms": self.avg_response_time_ms,
        }


class HierarchicalAgentTeam:
    """Organizes agents in manager-worker hierarchies.
    
    Manages team structure, member roles, promotions, and failure
    handling for hierarchical agent teams.
    
    Attributes:
        MIN_SUBTASKS_FOR_TEAM: Minimum subtasks to warrant team creation.
        MIN_INTERDEPENDENT_AGENTS: Minimum agents for team structure.
        MAX_LEVELS: Maximum hierarchy depth.
        WORKERS_PER_MANAGER_MIN: Minimum workers per manager.
        WORKERS_PER_MANAGER_MAX: Maximum workers per manager.
        PROMOTION_TASK_THRESHOLD: Tasks required for promotion eligibility.
        PROMOTION_SUCCESS_THRESHOLD: Success rate required for promotion.
    
    Requirements: 27.1, 27.2, 27.3, 27.4, 27.5
    """
    
    MIN_SUBTASKS_FOR_TEAM: int = 10
    MIN_INTERDEPENDENT_AGENTS: int = 3
    MAX_LEVELS: int = 3
    WORKERS_PER_MANAGER_MIN: int = 1
    WORKERS_PER_MANAGER_MAX: int = 10
    PROMOTION_TASK_THRESHOLD: int = 5
    PROMOTION_SUCCESS_THRESHOLD: float = 0.8
    
    def __init__(
        self,
        team_id: str,
        goal: str
    ) -> None:
        """Initialize the hierarchical team.
        
        Args:
            team_id: Unique identifier for this team.
            goal: The team's overall goal or objective.
        """
        self.team_id = team_id
        self.goal = goal
        self._members: dict[str, TeamMember] = {}
        self._hierarchy: dict[int, list[str]] = {}  # level -> [agent_ids]
        self._task_history: dict[str, list[dict]] = {}  # agent_id -> tasks
        self._logger = logging.getLogger(__name__)
    
    def add_member(
        self,
        agent_id: str,
        role: TeamRole,
        level: int,
        reports_to: Optional[str] = None
    ) -> bool:
        """Add a member to the team.
        
        Args:
            agent_id: ID of the agent to add.
            role: The agent's role in the team.
            level: Hierarchy level (1 = top).
            reports_to: ID of the manager this agent reports to.
            
        Returns:
            True if added successfully, False if already a member or invalid.
        """
        if agent_id in self._members:
            return False
        
        if level < 1 or level > self.MAX_LEVELS:
            return False
        
        # Validate reports_to exists if specified
        if reports_to and reports_to not in self._members:
            return False
        
        member = TeamMember(
            agent_id=agent_id,
            role=role,
            level=level,
            reports_to=reports_to,
        )
        
        self._members[agent_id] = member
        self._task_history[agent_id] = []
        
        if level not in self._hierarchy:
            self._hierarchy[level] = []
        self._hierarchy[level].append(agent_id)
        
        return True
    
    def remove_member(self, agent_id: str) -> bool:
        """Remove a member from the team.
        
        Args:
            agent_id: ID of the agent to remove.
            
        Returns:
            True if removed, False if not a member.
        """
        if agent_id not in self._members:
            return False
        
        member = self._members[agent_id]
        level = member.level
        
        # Remove from hierarchy
        if level in self._hierarchy and agent_id in self._hierarchy[level]:
            self._hierarchy[level].remove(agent_id)
        
        # Remove from members
        del self._members[agent_id]
        
        # Update reports_to for any members reporting to this agent
        for m in self._members.values():
            if m.reports_to == agent_id:
                m.reports_to = None
        
        return True
    
    def assign_manager(
        self,
        manager_id: str,
        workers: list[str]
    ) -> bool:
        """Assign a manager to a group of workers.
        
        Args:
            manager_id: ID of the manager agent.
            workers: List of worker agent IDs to assign.
            
        Returns:
            True if assignment successful, False otherwise.
        """
        if manager_id not in self._members:
            return False
        
        manager = self._members[manager_id]
        if not manager.role.is_managerial():
            return False
        
        # Check worker count limits
        current_workers = len([
            m for m in self._members.values()
            if m.reports_to == manager_id
        ])
        if current_workers + len(workers) > self.WORKERS_PER_MANAGER_MAX:
            return False
        
        # Assign workers to manager
        for worker_id in workers:
            if worker_id not in self._members:
                continue
            worker = self._members[worker_id]
            worker.reports_to = manager_id
            worker.level = manager.level + 1
        
        return True
    
    def is_eligible_for_promotion(
        self,
        agent_id: str
    ) -> bool:
        """Check if an agent is eligible for promotion.
        
        Agents are eligible if they have completed enough tasks
        with sufficient success rate.
        
        Args:
            agent_id: ID of the agent to check.
            
        Returns:
            True if eligible for promotion, False otherwise.
        """
        if agent_id not in self._members:
            return False
        
        member = self._members[agent_id]
        
        # Managers can't be promoted further (already at level 1)
        if member.role == TeamRole.MANAGER:
            return False
        
        # Check task count
        tasks = self._task_history.get(agent_id, [])
        if len(tasks) < self.PROMOTION_TASK_THRESHOLD:
            return False
        
        # Check success rate
        successful = sum(1 for t in tasks if t.get("success", False))
        success_rate = successful / len(tasks) if tasks else 0
        
        return success_rate >= self.PROMOTION_SUCCESS_THRESHOLD
    
    async def promote_worker(
        self,
        agent_id: str
    ) -> bool:
        """Promote a worker to a higher role.
        
        Args:
            agent_id: ID of the agent to promote.
            
        Returns:
            True if promoted successfully, False otherwise.
        """
        if not self.is_eligible_for_promotion(agent_id):
            return False
        
        member = self._members[agent_id]
        
        # Promote to next level
        if member.role == TeamRole.WORKER:
            new_role = TeamRole.REVIEWER
        elif member.role == TeamRole.REVIEWER:
            new_role = TeamRole.MANAGER
        else:
            return False
        
        # Update member
        old_level = member.level
        member.role = new_role
        member.level = max(1, member.level - 1)
        member.promoted_at = datetime.now()
        
        # Update hierarchy
        if old_level in self._hierarchy and agent_id in self._hierarchy[old_level]:
            self._hierarchy[old_level].remove(agent_id)
        
        new_level = member.level
        if new_level not in self._hierarchy:
            self._hierarchy[new_level] = []
        self._hierarchy[new_level].append(agent_id)
        
        self._logger.info(
            f"Promoted {agent_id} from {old_level} to {new_level} "
            f"with role {new_role.value}"
        )
        
        return True
    
    async def handle_manager_failure(
        self,
        manager_id: str
    ) -> Optional[str]:
        """Handle failure of a manager agent.
        
        Promotes the most senior worker/reviewer to take over.
        
        Args:
            manager_id: ID of the failed manager.
            
        Returns:
            ID of the new manager, or None if no replacement found.
        """
        if manager_id not in self._members:
            return None
        
        manager = self._members[manager_id]
        if manager.role != TeamRole.MANAGER:
            return None
        
        # Find workers reporting to this manager
        direct_reports = [
            agent_id for agent_id, m in self._members.items()
            if m.reports_to == manager_id
        ]
        
        if not direct_reports:
            return None
        
        # Find best candidate (highest level with best success rate)
        best_candidate = None
        best_score = -1
        
        for agent_id in direct_reports:
            member = self._members[agent_id]
            tasks = self._task_history.get(agent_id, [])
            
            successful = sum(1 for t in tasks if t.get("success", False))
            success_rate = successful / len(tasks) if tasks else 0
            
            # Score based on role seniority and success rate
            role_score = 2 if member.role == TeamRole.REVIEWER else 1
            score = role_score * 10 + success_rate * 100
            
            if score > best_score:
                best_score = score
                best_candidate = agent_id
        
        if best_candidate:
            # Promote to manager
            await self.promote_worker(best_candidate)
            new_manager = self._members[best_candidate]
            new_manager.reports_to = None
            
            # Reassign other workers
            for agent_id in direct_reports:
                if agent_id != best_candidate:
                    self._members[agent_id].reports_to = best_candidate
        
        return best_candidate
    
    def get_metrics(self) -> TeamMetrics:
        """Get team performance metrics.
        
        Returns:
            TeamMetrics instance with current team statistics.
        """
        total_tasks = 0
        successful_tasks = 0
        total_errors = 0
        response_times: list[float] = []
        
        for tasks in self._task_history.values():
            for task in tasks:
                total_tasks += 1
                if task.get("success", False):
                    successful_tasks += 1
                if task.get("error"):
                    total_errors += 1
                if "response_time_ms" in task:
                    response_times.append(task["response_time_ms"])
        
        completion_rate = successful_tasks / total_tasks if total_tasks > 0 else 0.0
        utilization = len(self._members) / max(len(self._members), 1)  # Placeholder
        avg_response = sum(response_times) / len(response_times) if response_times else 0.0
        
        return TeamMetrics(
            task_completion_rate=completion_rate,
            agent_utilization=utilization,
            error_count=total_errors,
            avg_response_time_ms=avg_response,
        )
    
    def record_task(
        self,
        agent_id: str,
        task: dict[str, Any]
    ) -> None:
        """Record a task result for an agent.
        
        Used for promotion eligibility and metrics calculation.
        
        Args:
            agent_id: ID of the agent.
            task: Task result dictionary with 'success' and other fields.
        """
        if agent_id not in self._task_history:
            self._task_history[agent_id] = []
        self._task_history[agent_id].append(task)
    
    def persist_state(self) -> dict:
        """Serialize team state for persistence.
        
        Returns:
            Dictionary containing team state.
        """
        return {
            "team_id": self.team_id,
            "goal": self.goal,
            "members": [m.to_dict() for m in self._members.values()],
            "hierarchy": {str(k): v for k, v in self._hierarchy.items()},
        }
    
    def restore_state(self, state: dict) -> None:
        """Restore team state from persisted data.
        
        Args:
            state: Dictionary from persist_state().
        """
        self.team_id = state.get("team_id", self.team_id)
        self.goal = state.get("goal", self.goal)
        
        self._members.clear()
        self._hierarchy.clear()
        
        for member_data in state.get("members", []):
            role_str = member_data.get("role", "worker")
            role = TeamRole(role_str) if role_str in [r.value for r in TeamRole] else TeamRole.WORKER
            
            member = TeamMember(
                agent_id=member_data["agent_id"],
                role=role,
                level=member_data.get("level", 1),
                reports_to=member_data.get("reports_to"),
                specialization=member_data.get("specialization", ""),
            )
            self._members[member.agent_id] = member
        
        # Rebuild hierarchy
        for member in self._members.values():
            if member.level not in self._hierarchy:
                self._hierarchy[member.level] = []
            self._hierarchy[member.level].append(member.agent_id)
    
    def get_member_count(self) -> int:
        """Get total number of team members.
        
        Returns:
            Number of members in the team.
        """
        return len(self._members)
    
    def get_managers(self) -> list[str]:
        """Get list of all manager IDs.
        
        Returns:
            List of agent IDs with MANAGER role.
        """
        return [
            agent_id for agent_id, m in self._members.items()
            if m.role == TeamRole.MANAGER
        ]

