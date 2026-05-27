from __future__ import annotations
from jarvis_ai.system_logger import trace_class

import asyncio
from typing import Optional

from jarvis_ai.bus import EventBus
from jarvis_ai.config import Settings
from jarvis_ai.interfaces.memory import IMemoryStore
from jarvis_ai.interfaces.tools import IToolRegistry

from .a2a import A2AOrchestrator

@trace_class
class SwarmOrchestrator:
    """Manages specialized sub-agents via the A2A protocol + persistent specialist agents."""
    def __init__(self, settings: Settings, memory: IMemoryStore, tools: IToolRegistry, backend: object, bus: EventBus = None, agent_manager: object = None):
        self.settings = settings
        self.memory = memory
        self.tools = tools
        self.backend = backend
        self.bus = bus
        self.agent_manager = agent_manager
        self.a2a = A2AOrchestrator(settings, memory, tools, backend, bus=bus)

    async def delegate_task(self, role: str, task_description: str) -> str:
        """Spawn a temporary sub-agent via A2A protocol."""
        if not self.backend:
            return "No backend available for swarm delegation."
        return await self.a2a.spawn_and_await(role, task_description)

    async def delegate_task_with_context(self, role: str, task_description: str, context: str) -> str:
        """Delegate with dependency context from DAG parent outputs."""
        return await self.a2a.spawn_and_await(role, task_description, context=context)

    async def delegate_to_specialist(self, agent_name: str, task: str, context: str = "") -> str:
        """Delegate to a persistent specialist agent via AgentManager."""
        if not self.agent_manager:
            return "Agent Swarm not initialized. Enable JARVIS_ENABLE_AGENT_SWARM."
        return await self.agent_manager.delegate(agent_name, task, context=context)

    async def delegate_parallel_specialists(self, tasks: list[tuple[str, str]]) -> dict[str, str]:
        """Delegate to multiple specialist agents in parallel."""
        if not self.agent_manager:
            return {}
        return await self.agent_manager.delegate_parallel(tasks)

    async def run_parallel(self, tasks: list[tuple[str, str]]) -> list[str]:
        """Run multiple agents in parallel and collect results."""
        coros = [self.a2a.spawn_agent(role, desc) for role, desc in tasks]
        conv_ids = await asyncio.gather(*coros)
        results = await asyncio.gather(*[self.a2a.await_agent(cid) for cid in conv_ids])
        return [r or "No result" for r in results]

    def get_active_agents(self) -> list[dict]:
        return self.a2a.get_active_agents()
