"""Capability expansion for agent self-improvement.

This module provides dynamic capability acquisition for agents,
including gap identification, research, tool creation, and validation.

Requirements: 22.1-22.7
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Optional
import uuid


class CapabilityStatus(str, Enum):
    """Status of a capability."""

    IDENTIFIED = "identified"
    RESEARCHING = "researching"
    DEVELOPING = "developing"
    TESTING = "testing"
    ACTIVE = "active"
    FAILED = "failed"
    ROLLED_BACK = "rolled_back"


@dataclass
class Capability:
    """A capability that can be acquired by agents.

    Attributes:
        capability_id: Unique identifier.
        name: Human-readable name.
        description: Description of what this capability provides.
        tools: Tools required for this capability.
        status: Current status.
        created_at: When this capability was created.
        activated_at: When activated, if applicable.
        documentation: Usage documentation.
        examples: Usage examples.
    """

    capability_id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    name: str = ""
    description: str = ""
    tools: list[str] = field(default_factory=list)
    status: CapabilityStatus = CapabilityStatus.IDENTIFIED
    created_at: datetime = field(default_factory=datetime.now)
    activated_at: Optional[datetime] = None
    documentation: str = ""
    examples: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary representation."""
        return {
            "capability_id": self.capability_id,
            "name": self.name,
            "description": self.description,
            "tools": list(self.tools),
            "status": self.status.value,
            "created_at": self.created_at.isoformat(),
            "activated_at": self.activated_at.isoformat() if self.activated_at else None,
            "documentation": self.documentation,
            "examples": list(self.examples),
        }


@dataclass
class CapabilityExpander:
    """Expands agent capabilities through research and tool creation.

    Identifies capability gaps, researches new capabilities, creates
    or extends tools, validates capabilities, and integrates them
    with existing agent workflows.

    Requirements: 22.1-22.7

    Attributes:
        capabilities: Known capabilities by ID.
        gaps: Identified capability gaps.
        research_results: Research results by capability name.
        rollback_stack: Changes that can be rolled back.
        documentation_callback: Callback for documentation updates.
    """

    capabilities: dict[str, Capability] = field(default_factory=dict)
    gaps: list[str] = field(default_factory=list)
    research_results: dict[str, dict[str, Any]] = field(default_factory=dict)
    rollback_stack: list[dict[str, Any]] = field(default_factory=list)
    documentation_callback: Optional[callable] = None
    _active_acquisitions: dict[str, Capability] = field(default_factory=dict)

    def identify_gap(self, task_description: str, missing_capability: str) -> Capability:
        """Identify and initiate acquisition of a capability gap.

        Immediately starts the acquisition process when a gap is identified.

        Args:
            task_description: Description of the task that revealed the gap.
            missing_capability: Name of the missing capability.

        Returns:
            The created Capability instance.
        """
        capability = Capability(
            name=missing_capability,
            description=f"Capability needed for: {task_description}",
            status=CapabilityStatus.IDENTIFIED,
        )

        self.capabilities[capability.capability_id] = capability
        self.gaps.append(missing_capability)

        # Immediately initiate acquisition
        self._active_acquisitions[capability.capability_id] = capability

        return capability

    def research_capability(self, capability_id: str) -> bool:
        """Research a new capability from documentation and tutorials.

        Args:
            capability_id: ID of the capability to research.

        Returns:
            True if research succeeded, False otherwise.
        """
        if capability_id not in self.capabilities:
            return False

        capability = self.capabilities[capability_id]
        capability.status = CapabilityStatus.RESEARCHING

        # In real implementation, would search documentation, tutorials, etc.
        # For now, create a placeholder research result
        research = {
            "capability_name": capability.name,
            "required_tools": [],
            "implementation_notes": "Research completed",
            "sources": [],
        }

        self.research_results[capability.name] = research
        return True

    def create_tools(
        self,
        capability_id: str,
        tool_definitions: Optional[list[dict[str, Any]]] = None,
    ) -> list[str]:
        """Create or extend tools for a capability.

        Args:
            capability_id: ID of the capability.
            tool_definitions: Optional tool definitions to create.

        Returns:
            List of created tool names.
        """
        if capability_id not in self.capabilities:
            return []

        capability = self.capabilities[capability_id]
        capability.status = CapabilityStatus.DEVELOPING

        created_tools = []

        if tool_definitions:
            for tool_def in tool_definitions:
                tool_name = tool_def.get("name", f"{capability.name}_tool")
                capability.tools.append(tool_name)
                created_tools.append(tool_name)

                # Add to rollback stack
                self.rollback_stack.append({
                    "type": "tool_created",
                    "tool_name": tool_name,
                    "capability_id": capability_id,
                    "timestamp": datetime.now().isoformat(),
                })

        return created_tools

    def validate_capability(
        self, capability_id: str, test_cases: Optional[list[dict[str, Any]]] = None
    ) -> bool:
        """Validate a new capability through testing.

        Args:
            capability_id: ID of the capability.
            test_cases: Optional test cases to run.

        Returns:
            True if validation passed, False otherwise.
        """
        if capability_id not in self.capabilities:
            return False

        capability = self.capabilities[capability_id]
        capability.status = CapabilityStatus.TESTING

        # In real implementation, would run actual tests
        # For now, assume validation passes if tools are defined
        if capability.tools:
            return True

        return False

    def rollback(self, capability_id: str) -> bool:
        """Roll back changes if capability acquisition fails.

        Args:
            capability_id: ID of the capability to roll back.

        Returns:
            True if rollback succeeded, False otherwise.
        """
        if capability_id not in self.capabilities:
            return False

        capability = self.capabilities[capability_id]
        capability.status = CapabilityStatus.FAILED

        # Roll back changes in reverse order
        changes_to_rollback = [
            c for c in self.rollback_stack
            if c.get("capability_id") == capability_id
        ][::-1]

        for change in changes_to_rollback:
            if change["type"] == "tool_created":
                # Remove tool from capability
                tool_name = change["tool_name"]
                if tool_name in capability.tools:
                    capability.tools.remove(tool_name)

        capability.status = CapabilityStatus.ROLLED_BACK
        self._active_acquisitions.pop(capability_id, None)

        return True

    def integrate_capability(
        self,
        capability_id: str,
        agent_types: Optional[list[str]] = None,
    ) -> bool:
        """Integrate a capability with agent workflows.

        Args:
            capability_id: ID of the capability.
            agent_types: Optional list of agent types to integrate with.

        Returns:
            True if integration succeeded, False otherwise.
        """
        if capability_id not in self.capabilities:
            return False

        capability = self.capabilities[capability_id]

        if capability.status != CapabilityStatus.TESTING:
            return False

        capability.status = CapabilityStatus.ACTIVE
        capability.activated_at = datetime.now()

        # Remove from gaps and active acquisitions
        if capability.name in self.gaps:
            self.gaps.remove(capability.name)
        self._active_acquisitions.pop(capability_id, None)

        return True

    def maintain_documentation(
        self,
        capability_id: str,
        documentation: str,
        examples: Optional[list[str]] = None,
    ) -> None:
        """Update documentation for a capability.

        Args:
            capability_id: ID of the capability.
            documentation: Documentation text.
            examples: Optional usage examples.
        """
        if capability_id not in self.capabilities:
            return

        capability = self.capabilities[capability_id]
        capability.documentation = documentation

        if examples:
            capability.examples.extend(examples)

        if self.documentation_callback:
            self.documentation_callback(capability)

    def get_capability(self, capability_id: str) -> Optional[Capability]:
        """Get a capability by ID.

        Args:
            capability_id: ID of the capability.

        Returns:
            Capability if found, None otherwise.
        """
        return self.capabilities.get(capability_id)

    def get_capabilities_by_status(self, status: CapabilityStatus) -> list[Capability]:
        """Get all capabilities with a specific status.

        Args:
            status: Status to filter by.

        Returns:
            List of matching capabilities.
        """
        return [c for c in self.capabilities.values() if c.status == status]

    def get_active_capabilities(self) -> list[Capability]:
        """Get all active capabilities.

        Returns:
            List of active capabilities.
        """
        return self.get_capabilities_by_status(CapabilityStatus.ACTIVE)

    def get_pending_gaps(self) -> list[str]:
        """Get all pending capability gaps.

        Returns:
            List of pending gap names.
        """
        return list(self.gaps)

    def get_stats(self) -> dict[str, Any]:
        """Get expander statistics.

        Returns:
            Dictionary with current state statistics.
        """
        return {
            "total_capabilities": len(self.capabilities),
            "active_capabilities": len(self.get_active_capabilities()),
            "pending_gaps": len(self.gaps),
            "active_acquisitions": len(self._active_acquisitions),
            "research_results": len(self.research_results),
            "rollback_entries": len(self.rollback_stack),
        }
