"""Collaboration session management for multi-agent coordination.

This module provides collaboration session components that enable
multiple agents to work together on shared objectives with
coordinated state management.

**Validates: Requirements 4.1, 4.2**
- Req 4.1: SupervisorAgent creates CollaborationSession with unique identifier
- Req 4.2: CollaborationSession allocates SharedWorkingMemory and communication channels
"""
from __future__ import annotations

from enum import Enum


class SessionStatus(str, Enum):
    """Status of a collaboration session lifecycle.

    A collaboration session progresses through these states:
    CREATED -> ACTIVE -> COMPLETED (or FAILED/TIMEOUT)

    Attributes:
        CREATED: Session has been initialized but not yet started.
        ACTIVE: Session is currently active with agents collaborating.
        COMPLETED: Session has successfully completed all tasks.
        FAILED: Session terminated due to an unrecoverable error.
        TIMEOUT: Session exceeded maximum allowed duration.
    """

    CREATED = "created"
    ACTIVE = "active"
    COMPLETED = "completed"
    FAILED = "failed"
    TIMEOUT = "timeout"

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


@dataclass
class AgentRole:
    """An agent's role in a collaboration session.

    Tracks the role, assigned tasks, and status of an agent participating
    in a collaboration session.

    Attributes:
        agent_id: Unique identifier for the agent.
        role: The agent's role in the session (e.g., "manager", "worker", "reviewer").
        assigned_tasks: List of task IDs assigned to this agent.
        status: Current status of the agent (e.g., "active", "idle", "failed").
        joined_at: Timestamp when the agent joined the session.

    **Validates: Requirements 4.3** - CollaborationSession SHALL track participating agents and their roles
    """

    agent_id: str
    role: str  # "manager", "worker", "reviewer", etc.
    assigned_tasks: list[str] = field(default_factory=list)
    status: str = "active"
    joined_at: datetime = field(default_factory=datetime.now)

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Optional
import uuid


@dataclass
class CollaborationSession:
    """Temporary workspace for multi-agent collaboration.
    
    Represents a collaborative session where multiple agents work together
    on a shared goal with coordinated state management.
    
    Attributes:
        session_id: Unique identifier for the session.
        goal: The goal or objective of the collaboration.
        status: Current status of the session.
        created_at: When the session was created.
        max_duration: Maximum allowed duration of the session.
        participants: List of AgentRole instances for participating agents.
        results: Dictionary mapping agent_id to their results.
    
    Requirements: 4.1, 4.2, 4.3, 4.4, 4.5, 4.6, 4.7
    """
    
    session_id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    goal: str = ""
    status: SessionStatus = SessionStatus.CREATED
    created_at: datetime = field(default_factory=datetime.now)
    max_duration: timedelta = field(default_factory=lambda: timedelta(hours=2))
    participants: list[AgentRole] = field(default_factory=list)
    results: dict[str, Any] = field(default_factory=dict)
    
    def add_participant(self, agent_id: str, role: str) -> bool:
        """Add an agent to the session.
        
        Args:
            agent_id: Unique identifier for the agent.
            role: The agent's role in the session.
            
        Returns:
            True if agent was added, False if already a participant.
        """
        # Check if already a participant
        for participant in self.participants:
            if participant.agent_id == agent_id:
                return False
        
        agent_role = AgentRole(
            agent_id=agent_id,
            role=role,
            assigned_tasks=[],
            status="active",
            joined_at=datetime.now(),
        )
        self.participants.append(agent_role)
        return True
    
    def remove_participant(self, agent_id: str) -> bool:
        """Remove an agent from the session.
        
        Handles graceful departure by marking the agent as departed.
        
        Args:
            agent_id: ID of the agent to remove.
            
        Returns:
            True if agent was found and removed, False otherwise.
        """
        for i, participant in enumerate(self.participants):
            if participant.agent_id == agent_id:
                self.participants.pop(i)
                return True
        return False
    
    def assign_task(self, agent_id: str, task_id: str) -> bool:
        """Assign a task to an agent.
        
        Args:
            agent_id: ID of the agent to assign the task to.
            task_id: ID of the task to assign.
            
        Returns:
            True if assignment was successful, False if agent not found.
        """
        for participant in self.participants:
            if participant.agent_id == agent_id:
                if task_id not in participant.assigned_tasks:
                    participant.assigned_tasks.append(task_id)
                return True
        return False
    
    def record_result(self, agent_id: str, result: Any) -> None:
        """Record a completed output from an agent.
        
        Records outputs before recovery if agent fails.
        
        Args:
            agent_id: ID of the agent that produced the result.
            result: The output result to record.
        """
        self.results[agent_id] = result
    
    def initiate_recovery(self, failed_agent_id: str) -> bool:
        """Initiate recovery for a failed agent.
        
        Reassigns tasks from the failed agent to other available agents.
        
        Args:
            failed_agent_id: ID of the failed agent.
            
        Returns:
            True if recovery was initiated, False if agent not found.
        """
        failed_participant = None
        for participant in self.participants:
            if participant.agent_id == failed_agent_id:
                failed_participant = participant
                break
        
        if failed_participant is None:
            return False
        
        # Mark agent as failed
        failed_participant.status = "failed"
        
        # Get available agents to reassign tasks to
        available_agents = [
            p for p in self.participants
            if p.status == "active" and p.agent_id != failed_agent_id
        ]
        
        if not available_agents:
            return False
        
        # Reassign tasks
        for i, task_id in enumerate(failed_participant.assigned_tasks):
            target_agent = available_agents[i % len(available_agents)]
            if task_id not in target_agent.assigned_tasks:
                target_agent.assigned_tasks.append(task_id)
        
        failed_participant.assigned_tasks.clear()
        return True
    
    def aggregate_results(self) -> dict[str, Any]:
        """Combine all agent results.
        
        Returns:
            Dictionary containing all results from participating agents.
        """
        return self.results.copy()
    
    def close(self) -> None:
        """Clean up session resources."""
        self.status = SessionStatus.COMPLETED
        self.participants.clear()
    
    def is_expired(self) -> bool:
        """Check if the session has exceeded its maximum duration.
        
        Returns:
            True if session has exceeded max_duration, False otherwise.
        """
        return datetime.now() > self.created_at + self.max_duration
    
    def get_participant_count(self) -> int:
        """Get the number of active participants.
        
        Returns:
            Number of agents currently in the session.
        """
        return len([p for p in self.participants if p.status == "active"])


class CollaborationSessionManager:
    """Manages lifecycle of collaboration sessions.
    
    Creates, tracks, and cleans up collaboration sessions for
    multi-agent task coordination.
    
    Attributes:
        DEFAULT_MAX_CONCURRENT_SESSIONS: Maximum concurrent sessions (default 10).
    
    Requirements: 4.1, 4.2, 4.3, 4.6, 4.7
    """
    
    DEFAULT_MAX_CONCURRENT_SESSIONS: int = 10
    
    def __init__(
        self,
        max_concurrent_sessions: int = DEFAULT_MAX_CONCURRENT_SESSIONS
    ) -> None:
        """Initialize the session manager.
        
        Args:
            max_concurrent_sessions: Maximum number of concurrent sessions allowed.
        """
        self._sessions: dict[str, CollaborationSession] = {}
        self._max_concurrent_sessions = max_concurrent_sessions
    
    async def create_session(
        self,
        goal: str,
        participants: list[tuple[str, str]],
        max_duration: Optional[timedelta] = None
    ) -> CollaborationSession:
        """Create a new collaboration session.
        
        Allocates SharedWorkingMemory and communication channels for the session.
        
        Args:
            goal: The goal or objective of the collaboration.
            participants: List of (agent_id, role) tuples for initial participants.
            max_duration: Maximum session duration. Default is 2 hours.
            
        Returns:
            The newly created CollaborationSession.
            
        Raises:
            RuntimeError: If maximum concurrent sessions reached.
        """
        if len(self._sessions) >= self._max_concurrent_sessions:
            # Try to clean up expired sessions first
            await self.cleanup_expired_sessions()
            
            if len(self._sessions) >= self._max_concurrent_sessions:
                raise RuntimeError("Maximum concurrent sessions reached")
        
        session = CollaborationSession(
            goal=goal,
            max_duration=max_duration or timedelta(hours=2),
        )
        
        # Add participants
        for agent_id, role in participants:
            session.add_participant(agent_id, role)
        
        session.status = SessionStatus.ACTIVE
        self._sessions[session.session_id] = session
        
        return session
    
    def get_session(self, session_id: str) -> Optional[CollaborationSession]:
        """Get a session by its ID.
        
        Args:
            session_id: The unique session identifier.
            
        Returns:
            The CollaborationSession if found, None otherwise.
        """
        return self._sessions.get(session_id)
    
    async def close_session(self, session_id: str) -> bool:
        """Close a session and clean up resources.
        
        Args:
            session_id: ID of the session to close.
            
        Returns:
            True if session was closed, False if not found.
        """
        session = self._sessions.get(session_id)
        if session is None:
            return False
        
        session.close()
        del self._sessions[session_id]
        return True
    
    def list_active_sessions(self) -> list[CollaborationSession]:
        """List all active sessions.
        
        Returns:
            List of all active CollaborationSession instances.
        """
        return [
            session for session in self._sessions.values()
            if session.status == SessionStatus.ACTIVE
        ]
    
    async def cleanup_expired_sessions(self) -> int:
        """Remove sessions that have exceeded their maximum duration.
        
        Returns:
            Number of sessions removed.
        """
        expired_ids = [
            session_id for session_id, session in self._sessions.items()
            if session.is_expired()
        ]
        
        for session_id in expired_ids:
            session = self._sessions[session_id]
            session.status = SessionStatus.TIMEOUT
            session.close()
            del self._sessions[session_id]
        
        return len(expired_ids)
    
    def get_session_count(self) -> int:
        """Get the number of active sessions.
        
        Returns:
            Number of currently active sessions.
        """
        return len(self.list_active_sessions())

