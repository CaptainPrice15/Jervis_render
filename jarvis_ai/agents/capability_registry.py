"""Dynamic capability registration for agents.

This module provides the CapabilityRegistry component, allowing agents to
dynamically register their capabilities, validating them, supporting inheritance,
and providing lookup and audit functionalities.

Validates: Requirements 31.1, 31.2, 31.3, 31.4, 31.5, 31.6, 31.7
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Optional


class CapabilityOperation(str, Enum):
    """Types of capability operations for audit logging."""
    REGISTER = "register"
    UPDATE = "update"
    VALIDATE = "validate"
    FLAG = "flag"


@dataclass
class CapabilityAuditLog:
    """Audit log entry for capability operations.
    
    Requirements: 31.7
    """
    agent_id: str
    operation: CapabilityOperation
    details: dict[str, Any]
    timestamp: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> dict[str, Any]:
        return {
            "agent_id": self.agent_id,
            "operation": self.operation.value,
            "details": self.details,
            "timestamp": self.timestamp.isoformat(),
        }


@dataclass
class CapabilityDiscrepancy:
    """Discrepancy between declared capabilities and actual tool access.
    
    Requirements: 31.5
    """
    agent_id: str
    missing_tools: list[str]
    unauthorized_capabilities: list[str]
    timestamp: datetime = field(default_factory=datetime.now)


class CapabilityRegistry:
    """Registry for managing agent capabilities.
    
    Allows dynamic registration, validation, updates, and lookup of agent
    capabilities, including support for inheritance and audit logging.
    
    Requirements: 31.1, 31.2, 31.3, 31.4, 31.5, 31.6, 31.7
    """
    def __init__(self):
        self._capabilities_by_agent: dict[str, set[str]] = {}
        self._inheritance_map: dict[str, str] = {}  # agent_id -> parent_agent_id
        self._audit_log: list[CapabilityAuditLog] = []
        self._discrepancies: list[CapabilityDiscrepancy] = []

    def maintain_audit_log(self, agent_id: str, operation: CapabilityOperation, details: dict[str, Any]) -> None:
        """Maintain audit log for all capability operations.
        
        Requirements: 31.7
        """
        entry = CapabilityAuditLog(agent_id=agent_id, operation=operation, details=details)
        self._audit_log.append(entry)

    def register(self, agent_id: str, capabilities: set[str], parent_id: Optional[str] = None) -> bool:
        """Register agent declared capabilities on creation.
        
        Allows agents to exist without registered capabilities if registration fails.
        
        Requirements: 31.1
        """
        try:
            inherited = set()
            if parent_id:
                self._inheritance_map[agent_id] = parent_id
                inherited = self.support_inheritance(parent_id)

            self._capabilities_by_agent[agent_id] = capabilities.union(inherited)
            self.maintain_audit_log(agent_id, CapabilityOperation.REGISTER, {
                "capabilities": list(capabilities), 
                "parent_id": parent_id,
                "status": "success"
            })
            return True
        except Exception as e:
            # Allow agents to exist without registered capabilities if registration fails
            self.maintain_audit_log(agent_id, CapabilityOperation.REGISTER, {"error": str(e), "status": "failed"})
            return False

    def support_inheritance(self, parent_id: str) -> set[str]:
        """Support capability inheritance from parent agent types.
        
        Requirements: 31.4
        """
        capabilities = set(self._capabilities_by_agent.get(parent_id, set()))
        current_parent = self._inheritance_map.get(parent_id)
        while current_parent:
            capabilities.update(self._capabilities_by_agent.get(current_parent, set()))
            current_parent = self._inheritance_map.get(current_parent)
        return capabilities

    def validate(self, agent_id: str, actual_tools: set[str]) -> bool:
        """Validate capability declarations against actual tool access.
        
        Requirements: 31.2
        """
        if agent_id not in self._capabilities_by_agent:
            return True # Not registered, so technically no discrepancy
        
        declared = self._capabilities_by_agent[agent_id]
        
        # Validates that all declared capabilities are present in actual_tools.
        unauthorized = [cap for cap in declared if cap not in actual_tools]
        
        if unauthorized:
            self.flag_discrepancy(agent_id, unauthorized_capabilities=unauthorized, missing_tools=[])
            self.maintain_audit_log(agent_id, CapabilityOperation.VALIDATE, {
                "status": "failed", 
                "unauthorized": unauthorized
            })
            return False
            
        self.maintain_audit_log(agent_id, CapabilityOperation.VALIDATE, {"status": "success"})
        return True

    def flag_discrepancy(self, agent_id: str, unauthorized_capabilities: list[str], missing_tools: list[str]) -> None:
        """Flag discrepancies when validation fails.
        
        Requirements: 31.5
        """
        discrepancy = CapabilityDiscrepancy(
            agent_id=agent_id,
            unauthorized_capabilities=unauthorized_capabilities,
            missing_tools=missing_tools
        )
        self._discrepancies.append(discrepancy)
        self.maintain_audit_log(agent_id, CapabilityOperation.FLAG, {
            "unauthorized": unauthorized_capabilities, 
            "missing_tools": missing_tools
        })

    def update(self, agent_id: str, new_capabilities: set[str]) -> bool:
        """Update registration when capabilities change.
        
        Requirements: 31.3
        """
        if agent_id not in self._capabilities_by_agent:
            # If not registered, just register
            return self.register(agent_id, new_capabilities)
            
        parent_id = self._inheritance_map.get(agent_id)
        inherited = self.support_inheritance(parent_id) if parent_id else set()
        
        self._capabilities_by_agent[agent_id] = new_capabilities.union(inherited)
        self.maintain_audit_log(agent_id, CapabilityOperation.UPDATE, {"new_capabilities": list(new_capabilities)})
        return True

    def lookup(self, agent_id: Optional[str] = None, capability_type: Optional[str] = None) -> list[str]:
        """Provide capability lookup by agent name or capability type.
        
        Requirements: 31.6
        """
        if agent_id:
            return list(self._capabilities_by_agent.get(agent_id, set()))
            
        if capability_type:
            matching_agents = []
            for a_id, caps in self._capabilities_by_agent.items():
                if capability_type in caps:
                    matching_agents.append(a_id)
            return matching_agents
            
        return []
        
    def get_audit_log(self, agent_id: Optional[str] = None) -> list[CapabilityAuditLog]:
        """Retrieve the audit log, optionally filtered by agent."""
        if agent_id:
            return [log for log in self._audit_log if log.agent_id == agent_id]
        return self._audit_log.copy()
        
    def get_discrepancies(self, agent_id: Optional[str] = None) -> list[CapabilityDiscrepancy]:
        """Retrieve discrepancies, optionally filtered by agent."""
        if agent_id:
            return [d for d in self._discrepancies if d.agent_id == agent_id]
        return self._discrepancies.copy()
