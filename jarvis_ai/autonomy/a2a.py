from __future__ import annotations
from jarvis_ai.system_logger import trace_class

import asyncio
import json
import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional

from jarvis_ai.bus import EventBus
from jarvis_ai.config import Settings
from jarvis_ai.interfaces.memory import IMemoryStore
from jarvis_ai.interfaces.tools import IToolRegistry


@dataclass
@trace_class
class AgentMessage:
    role: str
    content: str
    agent_id: str
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
@trace_class
class AgentConversation:
    id: str
    parent_id: Optional[str]
    goal: str
    role: str
    messages: list[AgentMessage] = field(default_factory=list)
    status: str = "active"  # active, completed, failed
    result: Optional[str] = None

    def add_message(self, role: str, content: str, agent_id: str) -> None:
        self.messages.append(AgentMessage(role=role, content=content, agent_id=agent_id))


@trace_class
class A2AOrchestrator:
    """Agent-to-Agent protocol for spawning sub-agents with structured communication."""
    def __init__(self, settings: Settings, memory: IMemoryStore, tools: IToolRegistry, backend: object, bus: EventBus = None):
        self.settings = settings
        self.memory = memory
        self.tools = tools
        self.backend = backend
        self.bus = bus
        self.conversations: dict[str, AgentConversation] = {}
        self._counter = 0

    def _next_id(self) -> str:
        self._counter += 1
        return f"conv_{self._counter}_{datetime.now().strftime('%H%M%S')}"

    async def spawn_agent(self, role: str, goal: str, parent_id: Optional[str] = None, context: Optional[str] = None) -> str:
        """Spawn a sub-agent with a specific role and return its conversation ID."""
        conv_id = self._next_id()
        conv = AgentConversation(id=conv_id, parent_id=parent_id, goal=goal, role=role)
        self.conversations[conv_id] = conv

        task_description = goal
        if context:
            task_description = f"{goal}\n\nContext:\n{context}"

        conv.add_message("system", f"You are a sub-agent with role: {role}", conv_id)

        system_prompt = (
            f"You are a sub-agent of Jervis with role: {role}.\n"
            f"You must accomplish: {task_description}\n"
            "When done, end with: [RESULT: <summary>]"
        )

        messages = [{"role": "user", "content": f"Begin task: {task_description}"}]

        async def tool_executor(name: str, args_json: str) -> str:
            try:
                return await self.tools.execute(name, args_json)
            except Exception as e:
                return f"Tool Error: {str(e)}"

        try:
            chunks = []
            full_response = ""
            async for chunk in self.backend.respond(
                system_prompt=system_prompt,
                messages=messages,
                tools=self.tools.list_for_model(),
                tool_executor=tool_executor,
                memory=self.memory,
                brain_context=None
            ):
                chunks.append(chunk)
                full_response = "".join(chunks)

            conv.add_message("assistant", full_response, conv_id)
            result_marker = "[RESULT:"
            if result_marker in full_response:
                idx = full_response.index(result_marker) + len(result_marker)
                end_idx = full_response.index("]", idx) if "]" in full_response[idx:] else len(full_response)
                conv.result = full_response[idx:end_idx].strip()
                conv.status = "completed"
            else:
                conv.result = full_response.strip()
                conv.status = "completed"

            if self.bus:
                await self.bus.emit("a2a.completed", "a2a", {
                    "conv_id": conv_id,
                    "role": role,
                    "result": conv.result,
                })

        except Exception as e:
            conv.status = "failed"
            conv.result = str(e)
            if self.bus:
                await self.bus.emit("a2a.failed", "a2a", {
                    "conv_id": conv_id,
                    "role": role,
                    "error": str(e),
                })

        return conv_id

    async def await_agent(self, conv_id: str, timeout: float = 120.0) -> Optional[str]:
        """Wait for a spawned agent to complete and return its result."""
        conv = self.conversations.get(conv_id)
        if not conv:
            return None
        start = datetime.now()
        while (datetime.now() - start).total_seconds() < timeout:
            if conv.status in ("completed", "failed"):
                return conv.result
            await asyncio.sleep(0.5)
        conv.status = "failed"
        conv.result = "timeout"
        return None

    async def spawn_and_await(self, role: str, goal: str, context: Optional[str] = None, timeout: float = 120.0) -> str:
        """Spawn a sub-agent and block until it returns a result."""
        conv_id = await self.spawn_agent(role, goal, context=context)
        result = await self.await_agent(conv_id, timeout=timeout)
        return result or "No result returned."

    def get_conversation(self, conv_id: str) -> Optional[AgentConversation]:
        return self.conversations.get(conv_id)

    def get_active_agents(self) -> list[dict[str, Any]]:
        return [
            {"id": cid, "role": c.role, "goal": c.goal, "status": c.status}
            for cid, c in self.conversations.items()
            if c.status == "active"
        ]
