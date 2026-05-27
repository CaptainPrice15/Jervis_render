"""Hierarchical agent factory with resource budgets and cascading control."""
from __future__ import annotations
from jarvis_ai.system_logger import trace_class

import asyncio
import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional, TYPE_CHECKING

from jarvis_ai.agents.factory import AgentFactory, AgentSlot, ROLE_TEMPLATES

if TYPE_CHECKING:
    from jarvis_ai.interfaces.memory import IMemoryStore
    from jarvis_ai.interfaces.tools import IToolRegistry


class ResourceExhaustedError(Exception):
    """Raised when an agent lacks resources to spawn a child."""
    pass


@dataclass
class ResourceBudget:
    """Resource allocation for an agent."""
    cpu_percent: float = 50.0
    memory_mb: float = 256.0
    max_children: int = 3
    max_depth: int = 2
    timeout_seconds: float = 120.0
    allowed_tools: Optional[set[str]] = None


@dataclass
class AgentSpawnRequest:
    """Request to spawn a child agent."""
    parent_id: str
    role: str
    task: str
    budget: ResourceBudget
    context: Optional[str] = None
    priority: int = 0


@dataclass
class ResourcePool:
    """Tracks resource usage for an agent hierarchy."""
    owner_id: str
    total_budget: ResourceBudget
    used: dict[str, float] = field(default_factory=lambda: {"cpu": 0.0, "memory": 0.0})
    children: list[str] = field(default_factory=list)
    depth: int = 0
    
    def can_allocate(self, budget: ResourceBudget) -> bool:
        """Check if pool has capacity for the requested budget."""
        if len(self.children) >= self.total_budget.max_children:
            return False
        if self.depth >= self.total_budget.max_depth:
            return False
        if self.used["cpu"] + budget.cpu_percent > self.total_budget.cpu_percent:
            return False
        if self.used["memory"] + budget.memory_mb > self.total_budget.memory_mb:
            return False
        return True
    
    def allocate(self, budget: ResourceBudget) -> "ResourcePool":
        """Create a child pool with allocated resources."""
        self.used["cpu"] += budget.cpu_percent
        self.used["memory"] += budget.memory_mb
        
        child_pool = ResourcePool(
            owner_id="",  # Set by caller
            total_budget=ResourceBudget(
                cpu_percent=min(budget.cpu_percent, self.total_budget.cpu_percent - self.used["cpu"]),
                memory_mb=min(budget.memory_mb, self.total_budget.memory_mb - self.used["memory"]),
                max_children=max(0, self.total_budget.max_children - 1),
                max_depth=self.total_budget.max_depth - 1,
                timeout_seconds=budget.timeout_seconds,
            ),
            depth=self.depth + 1,
        )
        return child_pool
    
    def release(self, budget: ResourceBudget) -> None:
        """Release resources when child terminates."""
        self.used["cpu"] = max(0, self.used["cpu"] - budget.cpu_percent)
        self.used["memory"] = max(0, self.used["memory"] - budget.memory_mb)


@trace_class
class HierarchicalAgentFactory(AgentFactory):
    """Agent factory with hierarchical spawning and resource management."""
    
    def __init__(
        self,
        memory: "IMemoryStore",
        tools: "IToolRegistry",
        backend: object,
        max_concurrent_agents: int = 5,
        memory_limit_mb: int = 500,
        max_depth: int = 3,
        default_budget: Optional[ResourceBudget] = None,
    ):
        super().__init__(memory, tools, backend, max_concurrent_agents, memory_limit_mb)
        
        self.max_depth = max_depth
        self.default_budget = default_budget or ResourceBudget(
            cpu_percent=50.0,
            memory_mb=256.0,
            max_children=3,
            max_depth=max_depth,
        )
        
        # Hierarchy tracking
        self._hierarchy: dict[str, list[str]] = {}  # parent_id -> [child_ids]
        self._resource_pools: dict[str, ResourcePool] = {}
        self._parent_map: dict[str, str] = {}  # child_id -> parent_id
        
        # Root pool for top-level agents
        self._root_pool = ResourcePool(
            owner_id="root",
            total_budget=ResourceBudget(
                cpu_percent=100.0,
                memory_mb=float(memory_limit_mb),
                max_children=max_concurrent_agents,
                max_depth=max_depth,
            ),
        )
    
    async def spawn_agent(
        self,
        role: str,
        goal: str,
        priority: int = 0,
        timeout: float = 120.0,
        tools: Optional[set[str]] = None,
        context: Optional[str] = None,
        parent_id: Optional[str] = None,
        budget: Optional[ResourceBudget] = None,
    ) -> str:
        """Spawn an agent, optionally as a child of another agent."""
        
        # Determine resource pool
        if parent_id:
            agent_id = await self._spawn_child(
                parent_id=parent_id,
                role=role,
                task=goal,
                budget=budget or self.default_budget,
                context=context,
                priority=priority,
            )
        else:
            agent_id = await super().spawn_agent(
                role=role,
                goal=goal,
                priority=priority,
                timeout=timeout,
                tools=tools,
                context=context,
            )
            # Create resource pool for top-level agent
            self._resource_pools[agent_id] = ResourcePool(
                owner_id=agent_id,
                total_budget=budget or self.default_budget,
            )
        
        return agent_id
    
    async def _spawn_child(
        self,
        parent_id: str,
        role: str,
        task: str,
        budget: ResourceBudget,
        context: Optional[str] = None,
        priority: int = 0,
    ) -> str:
        """Spawn a child agent with inherited constraints."""
        
        # Get parent pool
        parent_pool = self._resource_pools.get(parent_id)
        if not parent_pool:
            # Try to find parent in hierarchy
            parent_slot = self.active_agents.get(parent_id)
            if not parent_slot:
                raise ValueError(f"Parent agent {parent_id} not found")
            # Create pool on-demand
            parent_pool = ResourcePool(owner_id=parent_id, total_budget=self.default_budget)
            self._resource_pools[parent_id] = parent_pool
        
        # Verify resource availability
        if not parent_pool.can_allocate(budget):
            raise ResourceExhaustedError(
                f"Parent {parent_id} lacks resources (depth={parent_pool.depth}, "
                f"children={len(parent_pool.children)}, "
                f"cpu_used={parent_pool.used['cpu']:.1f}%, "
                f"mem_used={parent_pool.used['memory']:.1f}MB)"
            )
        
        # Allocate resources
        child_pool = parent_pool.allocate(budget)
        
        # Filter tools if restricted
        tool_set = budget.allowed_tools
        if tool_set is None:
            template = ROLE_TEMPLATES.get(role, ROLE_TEMPLATES["generalist"])
            tool_set = template["default_tools"]
        
        # Spawn the agent
        agent_id = await super().spawn_agent(
            role=role,
            goal=task,
            priority=priority,
            timeout=budget.timeout_seconds,
            tools=tool_set,
            context=context,
        )
        
        # Track hierarchy
        child_pool.owner_id = agent_id
        self._resource_pools[agent_id] = child_pool
        self._hierarchy.setdefault(parent_id, []).append(agent_id)
        self._parent_map[agent_id] = parent_id
        parent_pool.children.append(agent_id)
        
        logging.info(f"Spawned child agent {agent_id} under {parent_id} (depth={child_pool.depth})")
        
        return agent_id
    
    async def spawn_with_request(self, request: AgentSpawnRequest) -> str:
        """Spawn using a structured request object."""
        return await self._spawn_child(
            parent_id=request.parent_id,
            role=request.role,
            task=request.task,
            budget=request.budget,
            context=request.context,
            priority=request.priority,
        )
    
    async def terminate_agent(self, agent_id: str) -> bool:
        """Terminate an agent and release its resources."""
        # First, cascade terminate children
        await self.cascade_shutdown(agent_id)
        
        # Cancel the agent
        cancelled = await self.cancel(agent_id)
        
        # Release resources
        if agent_id in self._resource_pools:
            pool = self._resource_pools.pop(agent_id)
            
            # Update parent pool
            parent_id = self._parent_map.get(agent_id)
            if parent_id and parent_id in self._resource_pools:
                parent_pool = self._resource_pools[parent_id]
                parent_pool.release(pool.total_budget)
                if agent_id in parent_pool.children:
                    parent_pool.children.remove(agent_id)
        
        # Clean up tracking
        self._hierarchy.pop(agent_id, None)
        self._parent_map.pop(agent_id, None)
        
        return cancelled
    
    async def cascade_shutdown(self, parent_id: str) -> None:
        """Terminate all descendants of an agent."""
        children = self._hierarchy.get(parent_id, []).copy()
        
        for child_id in children:
            await self.terminate_agent(child_id)
    
    def get_hierarchy(self, agent_id: str) -> dict[str, Any]:
        """Get the hierarchy tree for an agent."""
        children = self._hierarchy.get(agent_id, [])
        
        return {
            "agent_id": agent_id,
            "depth": self._resource_pools.get(agent_id, ResourcePool("", ResourceBudget())).depth,
            "children": [self.get_hierarchy(cid) for cid in children],
            "resource_usage": self._resource_pools.get(agent_id, ResourcePool("", ResourceBudget())).used.copy(),
        }
    
    def get_children(self, agent_id: str) -> list[str]:
        """Get immediate children of an agent."""
        return self._hierarchy.get(agent_id, []).copy()
    
    def get_parent(self, agent_id: str) -> Optional[str]:
        """Get parent of an agent."""
        return self._parent_map.get(agent_id)
    
    def get_resource_status(self) -> dict[str, Any]:
        """Get overall resource usage."""
        total_cpu = sum(p.used["cpu"] for p in self._resource_pools.values())
        total_mem = sum(p.used["memory"] for p in self._resource_pools.values())
        
        return {
            "total_agents": len(self.active_agents),
            "active_agents": self._count_active(),
            "hierarchy_depth": max((p.depth for p in self._resource_pools.values()), default=0),
            "total_cpu_used": total_cpu,
            "total_memory_used_mb": total_mem,
            "root_pool": {
                "children": len(self._root_pool.children),
                "cpu_available": self._root_pool.total_budget.cpu_percent - self._root_pool.used["cpu"],
                "memory_available_mb": self._root_pool.total_budget.memory_mb - self._root_pool.used["memory"],
            },
        }
    
    def can_spawn_child(self, agent_id: str, budget: Optional[ResourceBudget] = None) -> bool:
        """Check if an agent can spawn a child."""
        pool = self._resource_pools.get(agent_id)
        if not pool:
            return False
        return pool.can_allocate(budget or self.default_budget)
