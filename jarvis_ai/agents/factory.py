"""Dynamic agent spawning with resource constraints."""
from __future__ import annotations
from jarvis_ai.system_logger import trace_class

import asyncio
import logging
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional, TYPE_CHECKING

if TYPE_CHECKING:
    from jarvis_ai.agents.base import SpecialistAgent
    from jarvis_ai.interfaces.memory import IMemoryStore
    from jarvis_ai.interfaces.tools import IToolRegistry

# Role templates for dynamic agent creation
ROLE_TEMPLATES = {
    "researcher": {
        "description": "Specialized in web research and information synthesis",
        "system_prompt": "You are a research specialist. Find, analyze, and synthesize information. Cite sources. Be thorough but concise.",
        "default_tools": {"web_search", "fetch_url", "deep_research", "read_document"},
    },
    "coder": {
        "description": "Specialized in writing and debugging code",
        "system_prompt": "You are a coding specialist. Write clean, efficient code. Explain your approach. Handle errors gracefully.",
        "default_tools": {"execute_python", "create_tool", "read_file", "write_file", "list_files"},
    },
    "analyst": {
        "description": "Specialized in data analysis and visualization",
        "system_prompt": "You are a data analyst. Analyze datasets, generate insights, create visualizations. Use statistical methods.",
        "default_tools": {"execute_python", "query_database", "read_document", "list_db_tables", "get_db_schema"},
    },
    "writer": {
        "description": "Specialized in content creation and editing",
        "system_prompt": "You are a writing specialist. Create clear, engaging content. Adapt tone to context. Edit for clarity.",
        "default_tools": {"read_file", "write_file", "web_search", "fetch_url"},
    },
    "automation": {
        "description": "Specialized in task automation and workflows",
        "system_prompt": "You are an automation specialist. Design and implement workflows. Chain tools efficiently. Handle failures.",
        "default_tools": {"run_shell", "click_on_screen", "type_text", "press_key", "take_screenshot"},
    },
    "generalist": {
        "description": "General-purpose agent for varied tasks",
        "system_prompt": "You are a versatile agent. Handle diverse tasks efficiently. Know when to request specialist help.",
        "default_tools": {"web_search", "read_file", "write_file", "execute_python", "current_time"},
    },
}


@dataclass
@trace_class
class AgentSlot:
    """Tracking info for an active agent."""
    agent_id: str
    role: str
    goal: str
    created_at: datetime
    task: asyncio.Task
    memory_usage_mb: float = 0.0


@trace_class
class AgentFactory:
    """Dynamically spawn agents with resource management."""
    
    def __init__(
        self,
        memory: "IMemoryStore",
        tools: "IToolRegistry",
        backend: object,
        max_concurrent_agents: int = 5,
        memory_limit_mb: int = 500,
    ):
        self.memory = memory
        self.tools = tools
        self.backend = backend
        self.max_concurrent_agents = max_concurrent_agents
        self.memory_limit_mb = memory_limit_mb
        
        self.active_agents: dict[str, AgentSlot] = {}
        self._slot_available = asyncio.Event()
        self._slot_available.set()
    
    def _count_active(self) -> int:
        """Count non-completed agents."""
        return sum(1 for slot in self.active_agents.values() if not slot.task.done())
    
    async def _wait_for_slot(self, priority: int = 0) -> None:
        """Wait until an agent slot is available."""
        while self._count_active() >= self.max_concurrent_agents:
            self._slot_available.clear()
            await self._slot_available.wait()
    
    def _release_slot(self) -> None:
        """Signal that a slot is available."""
        self._slot_available.set()
    
    async def spawn_agent(
        self,
        role: str,
        goal: str,
        priority: int = 0,
        timeout: float = 120.0,
        tools: Optional[set[str]] = None,
        context: Optional[str] = None,
    ) -> str:
        """Spawn a specialist agent. Returns agent_id."""
        await self._wait_for_slot(priority)
        
        agent_id = f"{role}_{uuid.uuid4().hex[:8]}"
        
        # Get role template
        template = ROLE_TEMPLATES.get(role, ROLE_TEMPLATES["generalist"])
        tool_set = tools if tools else template["default_tools"]
        
        # Create agent
        from jarvis_ai.agents.base import SpecialistAgent
        agent = SpecialistAgent(
            name=agent_id,
            description=template["description"],
            system_prompt=template["system_prompt"],
            tool_names=tool_set,
            memory=self.memory,
            tools=self.tools,
            backend=self.backend,
        )
        
        # Create execution task
        async def run_agent():
            try:
                result = await agent.process(goal, context=context or "")
                return result
            finally:
                self._release_slot()
        
        task = asyncio.create_task(run_agent())
        
        self.active_agents[agent_id] = AgentSlot(
            agent_id=agent_id,
            role=role,
            goal=goal,
            created_at=datetime.now(),
            task=task,
        )
        
        return agent_id
    
    async def get_result(self, agent_id: str, timeout: float = 60.0) -> Optional[str]:
        """Wait for and return agent result."""
        slot = self.active_agents.get(agent_id)
        if not slot:
            return None
        
        try:
            result = await asyncio.wait_for(slot.task, timeout=timeout)
            return result
        except asyncio.TimeoutError:
            return None
    
    def get_status(self, agent_id: str) -> Optional[dict[str, Any]]:
        """Get agent status."""
        slot = self.active_agents.get(agent_id)
        if not slot:
            return None
        
        return {
            "agent_id": agent_id,
            "role": slot.role,
            "goal": slot.goal[:100],
            "created_at": slot.created_at.isoformat(),
            "completed": slot.task.done(),
            "elapsed_seconds": (datetime.now() - slot.created_at).total_seconds(),
        }
    
    def list_active(self) -> list[dict[str, Any]]:
        """List all active agents."""
        return [
            self.get_status(aid) 
            for aid, slot in self.active_agents.items() 
            if not slot.task.done()
        ]
    
    async def cancel(self, agent_id: str) -> bool:
        """Cancel an agent."""
        slot = self.active_agents.get(agent_id)
        if not slot or slot.task.done():
            return False
        
        slot.task.cancel()
        try:
            await slot.task
        except asyncio.CancelledError:
            pass
        return True
    
    def get_available_roles(self) -> list[dict[str, str]]:
        """List available role templates."""
        return [
            {"role": role, "description": info["description"]}
            for role, info in ROLE_TEMPLATES.items()
        ]
