"""Agent lifecycle management components for dynamic agent spawning.

This module provides dataclasses and utilities for managing agent lifecycles,
including templates for agent configuration and lifecycle event tracking.

**Validates: Requirements 6.2** - Agent configuration for dynamic spawning.
**Validates: Requirements 6.6** - DynamicAgentSpawner SHALL track agent
lifecycle events for monitoring and debugging.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Optional
import uuid


class SpawnEventType(str, Enum):
    """Types of agent lifecycle events.

    Attributes:
        SPAWNED: Agent was successfully created and started.
        TERMINATED: Agent was intentionally shut down.
        FAILED: Agent encountered an error and stopped unexpectedly.
        RECOVERED: Agent was recovered from a failure state.
        IDLE_TIMEOUT: Agent was terminated due to inactivity.
    """

    SPAWNED = "spawned"
    TERMINATED = "terminated"
    FAILED = "failed"
    RECOVERED = "recovered"
    IDLE_TIMEOUT = "idle_timeout"


@dataclass
class AgentTemplate:
    """Template for creating and configuring agent instances.

    Stores configuration for spawning agents dynamically, including
    the agent class type, capabilities, default configuration, and
    resource requirements.

    Attributes:
        template_id: Unique identifier for this template.
        agent_class: The class or type name of the agent to instantiate.
        capabilities: Set of capability identifiers this agent type provides.
        default_config: Default configuration parameters for agent instances.
            Can include system_prompt, tool_names, and other agent-specific
            settings.
        resource_requirements: Resource constraints and requirements for
            instances created from this template. May include cpu_limit,
            memory_limit, max_api_calls_per_hour, etc.
        max_instances: Maximum number of concurrent instances allowed for
            this template. Defaults to 5.
        created_at: Timestamp when this template was created.
        metadata: Additional metadata about the template.

    Example:
        >>> template = AgentTemplate(
        ...     template_id="research_agent_v1",
        ...     agent_class="ResearchAgent",
        ...     capabilities={"web_search", "document_analysis"},
        ...     default_config={
        ...         "system_prompt": "You are a research specialist...",
        ...         "tool_names": {"web_search", "read_file"}
        ...     },
        ...     resource_requirements={"cpu_limit": 0.5, "memory_mb": 512}
        ... )
    """

    template_id: str
    agent_class: str
    capabilities: set[str] = field(default_factory=set)
    default_config: dict[str, Any] = field(default_factory=dict)
    resource_requirements: dict[str, Any] = field(default_factory=dict)
    max_instances: int = 5
    created_at: datetime = field(default_factory=datetime.now)
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        """Validate template attributes after initialization."""
        if not self.template_id:
            raise ValueError("template_id cannot be empty")
        if not self.agent_class:
            raise ValueError("agent_class cannot be empty")
        if self.max_instances < 1:
            raise ValueError(
                f"max_instances must be at least 1, got {self.max_instances}"
            )

    def to_dict(self) -> dict[str, Any]:
        """Convert the template to a dictionary representation.

        Returns:
            Dictionary containing all template attributes,
            suitable for serialization.
        """
        return {
            "template_id": self.template_id,
            "agent_class": self.agent_class,
            "capabilities": list(self.capabilities),
            "default_config": self.default_config,
            "resource_requirements": self.resource_requirements,
            "max_instances": self.max_instances,
            "created_at": self.created_at.isoformat(),
            "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AgentTemplate":
        """Create an AgentTemplate from a dictionary.

        Args:
            data: Dictionary containing template attributes.

        Returns:
            A new AgentTemplate instance.

        Raises:
            ValueError: If required fields are missing or invalid.
        """
        if "capabilities" in data and isinstance(data["capabilities"], list):
            data["capabilities"] = set(data["capabilities"])
        if "created_at" in data and isinstance(data["created_at"], str):
            data["created_at"] = datetime.fromisoformat(data["created_at"])
        return cls(**data)

    def get_config_value(self, key: str, default: Any = None) -> Any:
        """Get a configuration value from default_config.

        Args:
            key: The configuration key to look up.
            default: Default value if key is not found.

        Returns:
            The configuration value or default.
        """
        return self.default_config.get(key, default)

    def get_resource_limit(self, resource: str, default: Any = None) -> Any:
        """Get a resource requirement value.

        Args:
            resource: The resource name (e.g., 'cpu_limit', 'memory_mb').
            default: Default value if resource is not specified.

        Returns:
            The resource limit value or default.
        """
        return self.resource_requirements.get(resource, default)

    def has_capability(self, capability: str) -> bool:
        """Check if this template provides a specific capability.

        Args:
            capability: The capability to check for.

        Returns:
            True if the capability is in the template's capabilities set.
        """
        return capability in self.capabilities

    def merge_config(self, override_config: dict[str, Any]) -> dict[str, Any]:
        """Merge default config with override values.

        Args:
            override_config: Configuration values to override defaults.

        Returns:
            Merged configuration dictionary.
        """
        merged = dict(self.default_config)
        merged.update(override_config)
        return merged


@dataclass
class SpawnEvent:
    """Record of an agent lifecycle event.

    Tracks significant events in an agent's lifecycle for monitoring,
    debugging, and auditing purposes. Used by DynamicAgentSpawner to
    maintain a complete history of agent creation and destruction.

    Attributes:
        event_id: Unique identifier for this event. Auto-generated if not provided.
        agent_id: Unique identifier of the agent this event pertains to.
        agent_type: Type/category of the agent (e.g., "research_agent", "coding_agent").
        event_type: The type of lifecycle event (spawned, terminated, failed, etc.).
        timestamp: When the event occurred. Defaults to current time.
        reason: Human-readable explanation for the event (e.g., "workload increase",
            "idle timeout", "error: out of memory").
        parent_agent_id: ID of the agent that initiated this spawn, if applicable.
            Used for tracking hierarchical agent relationships.

    Example:
        >>> event = SpawnEvent(
        ...     agent_id="research_agent_001",
        ...     agent_type="research_agent",
        ...     event_type=SpawnEventType.SPAWNED,
        ...     reason="Workload exceeded capacity",
        ...     parent_agent_id="supervisor_agent"
        ... )
    """

    agent_id: str
    agent_type: str
    event_type: str
    timestamp: datetime = field(default_factory=datetime.now)
    reason: str = ""
    event_id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    parent_agent_id: Optional[str] = None

    def __post_init__(self) -> None:
        """Validate spawn event attributes after initialization."""
        if not self.agent_id:
            raise ValueError("agent_id cannot be empty")
        if not self.agent_type:
            raise ValueError("agent_type cannot be empty")
        if not self.event_type:
            raise ValueError("event_type cannot be empty")

        # Validate event_type is a known value
        valid_types = {e.value for e in SpawnEventType}
        if self.event_type not in valid_types:
            raise ValueError(
                f"event_type must be one of {valid_types}, got '{self.event_type}'"
            )

    def to_dict(self) -> dict:
        """Convert the event to a dictionary for serialization.

        Returns:
            Dictionary representation of the event with all fields.
        """
        return {
            "event_id": self.event_id,
            "agent_id": self.agent_id,
            "agent_type": self.agent_type,
            "event_type": self.event_type,
            "timestamp": self.timestamp.isoformat(),
            "reason": self.reason,
            "parent_agent_id": self.parent_agent_id,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "SpawnEvent":
        """Create a SpawnEvent from a dictionary.

        Args:
            data: Dictionary containing event data. Must include agent_id,
                agent_type, and event_type. Other fields are optional.

        Returns:
            A new SpawnEvent instance.

        Raises:
            KeyError: If required fields are missing.
            ValueError: If field values are invalid.
        """
        timestamp = data.get("timestamp")
        if isinstance(timestamp, str):
            timestamp = datetime.fromisoformat(timestamp)
        elif timestamp is None:
            timestamp = datetime.now()

        return cls(
            event_id=data.get("event_id", uuid.uuid4().hex[:12]),
            agent_id=data["agent_id"],
            agent_type=data["agent_type"],
            event_type=data["event_type"],
            timestamp=timestamp,
            reason=data.get("reason", ""),
            parent_agent_id=data.get("parent_agent_id"),
        )


class SpawnPolicy(str, Enum):
    """Policy for when and how agents are spawned.

    Attributes:
        ON_DEMAND: Spawn agents only when explicitly requested or needed.
        PREEMPTIVE: Spawn agents proactively based on predicted demand.
        SCHEDULED: Spawn agents according to a predefined schedule.
    """

    ON_DEMAND = "on_demand"
    PREEMPTIVE = "preemptive"
    SCHEDULED = "scheduled"


@dataclass
class DynamicAgentSpawner:
    """Manages dynamic agent creation based on workload.

    Creates and terminates agent instances based on demand, resource
    availability, and configured policies. Tracks lifecycle events
    and manages idle agent cleanup.

    Requirements: 6.1, 6.2, 6.3, 6.4, 6.5, 6.6, 6.7

    Attributes:
        max_agents: Maximum concurrent agents (default 20).
        idle_timeout_seconds: Idle timeout before termination (default 300).
        templates: Registered agent templates by template_id.
        active_agents: Currently active agents by agent_id.
        spawn_events: History of lifecycle events.
    """

    max_agents: int = 20
    idle_timeout_seconds: float = 300.0
    templates: dict[str, AgentTemplate] = field(default_factory=dict)
    active_agents: dict[str, dict[str, Any]] = field(default_factory=dict)
    spawn_events: list[SpawnEvent] = field(default_factory=list)
    _pending_tasks: list[dict[str, Any]] = field(default_factory=list)
    _agent_idle_since: dict[str, datetime] = field(default_factory=dict)

    def register_template(self, template: AgentTemplate) -> None:
        """Register an agent template for spawning.

        Args:
            template: The AgentTemplate to register.
        """
        self.templates[template.template_id] = template

    def spawn(
        self,
        template_id: str,
        agent_id: Optional[str] = None,
        config_override: Optional[dict[str, Any]] = None,
        reason: str = "",
        parent_agent_id: Optional[str] = None,
    ) -> Optional[str]:
        """Create a new agent instance from a template.

        Args:
            template_id: ID of the template to use.
            agent_id: Optional specific ID for the agent.
            config_override: Configuration to override template defaults.
            reason: Reason for spawning (for logging).
            parent_agent_id: ID of agent requesting spawn.

        Returns:
            Agent ID if spawned successfully, None otherwise.
        """
        if template_id not in self.templates:
            return None

        template = self.templates[template_id]

        # Check max instances for this template
        active_count = sum(
            1
            for a in self.active_agents.values()
            if a.get("template_id") == template_id
        )
        if active_count >= template.max_instances:
            return None

        # Check global max agents
        if len(self.active_agents) >= self.max_agents:
            return None

        # Generate agent ID if not provided
        if agent_id is None:
            agent_id = f"{template.agent_class}_{uuid.uuid4().hex[:8]}"

        # Merge configuration
        config = template.merge_config(config_override or {})

        # Create agent record
        self.active_agents[agent_id] = {
            "agent_id": agent_id,
            "template_id": template_id,
            "agent_class": template.agent_class,
            "config": config,
            "spawned_at": datetime.now(),
            "parent_agent_id": parent_agent_id,
        }

        # Reset idle tracking
        self._agent_idle_since[agent_id] = datetime.now()

        # Record event
        event = SpawnEvent(
            agent_id=agent_id,
            agent_type=template.agent_class,
            event_type=SpawnEventType.SPAWNED.value,
            reason=reason or "spawned via DynamicAgentSpawner",
            parent_agent_id=parent_agent_id,
        )
        self.spawn_events.append(event)

        return agent_id

    def terminate(
        self, agent_id: str, reason: str = "", force: bool = False
    ) -> bool:
        """Terminate an agent instance.

        Args:
            agent_id: ID of the agent to terminate.
            reason: Reason for termination.
            force: If True, terminate even if has pending tasks.

        Returns:
            True if terminated successfully, False otherwise.
        """
        if agent_id not in self.active_agents:
            return False

        agent_info = self.active_agents[agent_id]

        # Check for pending tasks unless forced
        if not force and agent_info.get("has_pending_tasks", False):
            return False

        # Record event
        event = SpawnEvent(
            agent_id=agent_id,
            agent_type=agent_info.get("agent_class", "unknown"),
            event_type=SpawnEventType.TERMINATED.value,
            reason=reason or "terminated via DynamicAgentSpawner",
        )
        self.spawn_events.append(event)

        # Remove from active agents
        del self.active_agents[agent_id]
        self._agent_idle_since.pop(agent_id, None)

        return True

    def scale_to(self, template_id: str, target_count: int, reason: str = "") -> int:
        """Scale agents of a specific type to target count.

        Args:
            template_id: ID of the template to scale.
            target_count: Desired number of instances.
            reason: Reason for scaling.

        Returns:
            Actual count after scaling operation.
        """
        if template_id not in self.templates:
            return 0

        template = self.templates[template_id]
        current = [
            aid
            for aid, a in self.active_agents.items()
            if a.get("template_id") == template_id
        ]
        current_count = len(current)

        if current_count < target_count:
            # Scale up
            to_spawn = min(
                target_count - current_count,
                template.max_instances - current_count,
                self.max_agents - len(self.active_agents),
            )
            for _ in range(to_spawn):
                self.spawn(template_id, reason=reason)
        elif current_count > target_count:
            # Scale down (terminate idle agents first)
            to_terminate = current_count - target_count
            idle_agents = self.get_idle_agents(template_id)
            for agent_id in idle_agents[:to_terminate]:
                self.terminate(agent_id, reason=reason or "scaling down")

        return len(
            [a for a in self.active_agents.values() if a.get("template_id") == template_id]
        )

    def get_idle_agents(self, template_id: Optional[str] = None) -> list[str]:
        """Get list of idle agents, optionally filtered by template.

        Args:
            template_id: Optional template ID to filter by.

        Returns:
            List of agent IDs that have been idle > idle_timeout_seconds.
        """
        idle = []
        now = datetime.now()
        for agent_id, idle_since in self._agent_idle_since.items():
            elapsed = (now - idle_since).total_seconds()
            if elapsed >= self.idle_timeout_seconds:
                if template_id is None:
                    idle.append(agent_id)
                elif self.active_agents.get(agent_id, {}).get("template_id") == template_id:
                    idle.append(agent_id)
        return idle

    def cleanup_idle(self) -> int:
        """Terminate all idle agents.

        Returns:
            Number of agents terminated.
        """
        idle = self.get_idle_agents()
        count = 0
        for agent_id in idle:
            if self.terminate(agent_id, reason="idle timeout"):
                count += 1
        return count

    def queue_task(self, task: dict[str, Any]) -> None:
        """Queue a task when spawning fails.

        Args:
            task: Task details to queue.
        """
        self._pending_tasks.append(task)

    def mark_active(self, agent_id: str) -> None:
        """Mark an agent as active (not idle).

        Args:
            agent_id: ID of the agent to mark active.
        """
        if agent_id in self.active_agents:
            self._agent_idle_since[agent_id] = datetime.now()
            self.active_agents[agent_id]["has_pending_tasks"] = True

    def mark_idle(self, agent_id: str) -> None:
        """Mark an agent as idle.

        Args:
            agent_id: ID of the agent to mark idle.
        """
        if agent_id in self.active_agents:
            self._agent_idle_since[agent_id] = datetime.now()
            self.active_agents[agent_id]["has_pending_tasks"] = False

    def get_stats(self) -> dict[str, Any]:
        """Get spawner statistics.

        Returns:
            Dictionary with current state statistics.
        """
        return {
            "max_agents": self.max_agents,
            "active_count": len(self.active_agents),
            "idle_count": len(self.get_idle_agents()),
            "templates_registered": len(self.templates),
            "events_recorded": len(self.spawn_events),
            "pending_tasks": len(self._pending_tasks),
        }
