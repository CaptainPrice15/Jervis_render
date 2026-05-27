from __future__ import annotations
from jarvis_ai.system_logger import trace_class

import asyncio
import json
import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional

from jarvis_ai.interfaces.memory import IMemoryStore
from jarvis_ai.interfaces.tools import IToolRegistry


@dataclass
@trace_class
class SpecialistAgent:
    """A persistent specialist sub-agent under the Jarvis master.

    Each agent has:
    - A unique name and description (for master routing)
    - A specialized system prompt (its persona/skill)
    - A filtered subset of tools it can use
    - Its own conversation history (persistent across calls)
    """

    name: str
    description: str
    system_prompt: str
    tool_names: set[str]
    memory: IMemoryStore
    tools: IToolRegistry
    backend: object

    conversation_history: list[dict[str, str]] = field(default_factory=list)
    task_count: int = 0
    last_task: str = ""
    last_result: str = ""
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())

    async def process(self, task: str, context: str = "") -> str:
        """Execute a task using this agent's specialized system prompt and tool subset.

        Returns the agent's full response text.
        """
        self.task_count += 1
        self.last_task = task

        filtered_tools = self._filter_tools()

        enriched_prompt = self.system_prompt
        if context:
            enriched_prompt += f"\n\nContext from master:\n{context}"

        messages = list(self.conversation_history)
        messages.append({"role": "user", "content": task})

        async def tool_executor(name: str, args_json: str) -> str:
            if name not in self.tool_names:
                return f"Error: Tool '{name}' is not available to {self.name}. Allowed tools: {', '.join(sorted(self.tool_names))}"
            try:
                return await self.tools.execute(name, args_json)
            except Exception as e:
                return f"Tool Error: {str(e)}"

        try:
            full_text = ""
            async for chunk in self.backend.respond(
                system_prompt=enriched_prompt,
                messages=messages,
                tools=filtered_tools,
                tool_executor=tool_executor,
                memory=self.memory,
                brain_context=None,
            ):
                full_text += chunk
        except Exception as e:
            # Try fallback: respond_full (non-streaming)
            try:
                response = await self.backend.respond_full(
                    system_prompt=enriched_prompt,
                    messages=messages,
                    tools=filtered_tools,
                    tool_executor=tool_executor,
                    memory=self.memory,
                    brain_context=None,
                )
                full_text = response.text
            except Exception as e2:
                full_text = f"{self.name} error: {e2}"

        self.conversation_history.append({"role": "user", "content": task})
        self.conversation_history.append({"role": "assistant", "content": full_text})

        max_history = 20
        if len(self.conversation_history) > max_history * 2:
            self.conversation_history = self.conversation_history[-max_history * 2:]

        self.last_result = full_text
        return full_text

    def get_status(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "task_count": self.task_count,
            "last_task": self.last_task[:100] if self.last_task else "",
            "last_result_preview": self.last_result[:200] if self.last_result else "",
            "conversation_length": len(self.conversation_history),
            "created_at": self.created_at,
        }

    def reset_conversation(self) -> None:
        self.conversation_history.clear()

    def _filter_tools(self) -> list[dict[str, Any]]:
        all_tools = self.tools.list_for_model()
        return [t for t in all_tools if t.get("function", {}).get("name") in self.tool_names]
