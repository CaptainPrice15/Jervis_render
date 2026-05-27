from __future__ import annotations
from jarvis_ai.system_logger import trace_class

import asyncio
import logging
from dataclasses import dataclass, field
from typing import Any, Optional

from jarvis_ai.bus import EventBus
from jarvis_ai.config import Settings
from jarvis_ai.interfaces.memory import IMemoryStore
from jarvis_ai.interfaces.tools import IToolRegistry


def _lazy_import_creator(module_path: str, func_name: str):
    """Return a wrapper that lazily imports the creator function on first call."""
    _cached = {}

    def _wrapper(*args, **kwargs):
        if "fn" not in _cached:
            import importlib
            mod = importlib.import_module(module_path)
            _cached["fn"] = getattr(mod, func_name)
        return _cached["fn"](*args, **kwargs)

    return _wrapper


@dataclass
@trace_class
class _DelegationResult:
    agent_name: str
    task: str
    result: str
    success: bool
    duration_ms: float


@trace_class
class AgentManager:
    """Registry, routing, and delegation layer for all specialist sub-agents.

    The master Jarvis assistant uses this to delegate specialized tasks
    to the appropriate specialist agent and collect results.
    """

    def __init__(
        self,
        settings: Settings,
        memory: IMemoryStore,
        tools: IToolRegistry,
        backend: object,
        bus: Optional[EventBus] = None,
    ):
        self.settings = settings
        self.memory = memory
        self.tools = tools
        self.backend = backend
        self.bus = bus
        self.agents: dict[str, Any] = {}
        self._creators: dict[str, Any] = {}
        self._enabled = False

    def initialize(self) -> None:
        """Record specialist agent creators for lazy-loading on demand."""
        if self._enabled:
            return
        self._enabled = True

        creators = [
            ("research_agent", _lazy_import_creator("jarvis_ai.agents.research_agent", "create_research_agent")),
            ("music_agent", _lazy_import_creator("jarvis_ai.agents.music_agent", "create_music_agent")),
            ("youtube_agent", _lazy_import_creator("jarvis_ai.agents.youtube_agent", "create_youtube_agent")),
            ("coding_agent", _lazy_import_creator("jarvis_ai.agents.coding_agent", "create_coding_agent")),
            ("system_agent", _lazy_import_creator("jarvis_ai.agents.system_agent", "create_system_agent")),
            ("email_agent", _lazy_import_creator("jarvis_ai.agents.email_agent", "create_email_agent")),
            ("data_analyst", _lazy_import_creator("jarvis_ai.agents.data_analyst_agent", "create_data_analyst_agent")),
            ("automation", _lazy_import_creator("jarvis_ai.agents.automation_agent", "create_automation_agent")),
            ("documentation", _lazy_import_creator("jarvis_ai.agents.documentation_agent", "create_documentation_agent")),
            ("security", _lazy_import_creator("jarvis_ai.agents.security_agent", "create_security_agent")),
            ("testing", _lazy_import_creator("jarvis_ai.agents.testing_agent", "create_testing_agent")),
            ("planner", _lazy_import_creator("jarvis_ai.agents.planner_agent", "create_planner_agent")),
            ("learning", _lazy_import_creator("jarvis_ai.agents.learning_agent", "create_learning_agent")),
        ]
        self._creators = dict(creators)
        logging.info("AgentManager: registered creators for 13 specialist agents (lazy-loading enabled)")

        if self.bus:
            self.bus.subscribe("agent.delegate", self._on_delegate_event)

    async def delegate(
        self, agent_name: str, task: str, context: str = ""
    ) -> str:
        """Route a task to a specific specialist agent, lazy-loading on demand."""
        agent = self.agents.get(agent_name)
        if not agent:
            creator = self._creators.get(agent_name)
            if creator:
                try:
                    agent = creator(self.memory, self.tools, self.backend)
                    self.agents[agent_name] = agent
                    logging.info(f"AgentManager: lazy-registered and loaded '{agent_name}'")
                except Exception as e:
                    logging.warning(f"AgentManager: failed to lazy-load '{agent_name}': {e}")
                    return f"Failed to load agent '{agent_name}': {e}"
            else:
                available = ", ".join(sorted(self._creators.keys() if self._creators else self.agents.keys()))
                return f"Agent '{agent_name}' not found. Available agents: {available}"

        # Announce agent activation
        friendly_name = agent_name.replace("_", " ").title()
        if "Youtube" in friendly_name:
            friendly_name = friendly_name.replace("Youtube", "YouTube")

        try:
            from jarvis_ai.term import tag
            print(f"\n{tag(f'Using {friendly_name}...')}", flush=True)
        except Exception:
            print(f"\n  * Using {friendly_name}...", flush=True)

        from jarvis_ai.voice import get_voice_instance
        voice = get_voice_instance()
        if voice and voice.can_speak:
            voice.speak(f"Using {friendly_name}.")

        import time
        start = time.monotonic()
        logging.info(f"AgentManager: delegating to {agent_name} - task: {task[:60]}...")
        try:
            result = await agent.process(task, context=context)
            duration = (time.monotonic() - start) * 1000

            if self.memory:
                self.memory.add_fact(
                    f"Delegated '{task[:60]}...' to {agent_name} ({duration:.0f}ms)",
                    source="agent_manager",
                )

            logging.info(f"AgentManager: {agent_name} completed in {duration:.0f}ms")

            if self.bus:
                await self.bus.emit("agent.result", "agent_manager", {
                    "agent_name": agent_name,
                    "task": task,
                    "result_preview": result[:300],
                    "duration_ms": duration,
                    "success": True,
                })

            return result
        except Exception as e:
            duration = (time.monotonic() - start) * 1000
            error_msg = f"{agent_name} error: {e}"
            logging.error(f"AgentManager: {agent_name} failed after {duration:.0f}ms - {e}")

            if self.bus:
                await self.bus.emit("agent.result", "agent_manager", {
                    "agent_name": agent_name,
                    "task": task,
                    "error": str(e),
                    "duration_ms": duration,
                    "success": False,
                })

            return error_msg
        finally:
            # Aggressively reclaim memory after delegation
            import gc
            gc.collect()

    async def delegate_parallel(
        self, tasks: list[tuple[str, str]], context: str = ""
    ) -> dict[str, str]:
        """Delegate multiple tasks to agents in parallel.

        Args:
            tasks: List of (agent_name, task_description) tuples.

        Returns:
            Dict mapping agent_name -> result text.
        """
        coros = [self.delegate(name, task, context=context) for name, task in tasks]
        results = await asyncio.gather(*coros, return_exceptions=True)
        return {
            name: (str(r) if not isinstance(r, Exception) else f"Error: {r}")
            for (name, _), r in zip(tasks, results)
        }

    def route(self, task: str) -> Optional[str]:
        """Auto-detect the best agent for a task based on keywords.

        Returns the agent name, or None if no clear match.
        """
        lower = task.lower()

        strong_signals = {
            "research_agent": [
                "research", "deep research", "investigate", "study",
                "tell me about", "what is", "explain", "find information",
                "look up", "search for", "fact check", "how does",
            ],
            "music_agent": [
                "play music", "play song", "play some", "play a song",
                "music", "volume", "mute", "unmute", "louder", "quieter",
                "turn up", "turn down",
            ],
            "youtube_agent": [
                "youtube", "play video", "watch", "video on",
            ],
            "coding_agent": [
                "write code", "write a program", "create a script",
                "python", "program", "debug", "refactor", "function",
                "implement", "sql query", "database",
            ],
            "system_agent": [
                "system info", "system status", "cpu", "memory",
                "disk", "process", "running", "kill", "files in",
                "list files", "environment",
            ],
            "email_agent": [
                "email", "mail", "inbox", "send email", "calendar",
                "appointment", "meeting", "schedule",
            ],
            "data_analyst": [
                "analyze", "analyze data", "data analysis", "statistics", "statistical",
                "visualization", "chart", "graph", "plot", "histogram",
                "data insights", "csv", "excel", "dataframe", "pandas",
                "mean", "median", "correlation", "trend", "outlier",
                "missing values", "impute", "anomaly detection",
            ],
        }

        for agent_name, signals in strong_signals.items():
            for signal in signals:
                if signal in lower:
                    return agent_name

        return None

    def list_agents(self) -> list[dict[str, Any]]:
        descriptions = {
            "research_agent": "Web research, query search, and information gathering specialist",
            "music_agent": "Music playback, volume control, and audio management specialist",
            "youtube_agent": "YouTube playback, video search, and playlist management specialist",
            "coding_agent": "Coding specialist - writes, improves, and refactors Python/C# code",
            "system_agent": "System monitoring, process management, and files control specialist",
            "email_agent": "Email IMAP/SMTP and Google Calendar integration specialist",
            "data_analyst": "Data analysis, statistical modeling, and plotting visualizations specialist",
            "automation": "Web automation, browser clicking, and form-filling specialist",
            "documentation": "Technical writing, documentation generation, and reading specialist",
            "security": "Security vulnerability scanning, honey-pot monitoring, and threat detection specialist",
            "testing": "Unit test writing, executing pytest, and test coverage specialist",
            "planner": "Task decomposition, BDI belief management, and goal planning specialist",
            "learning": "Autonomous internet self-learning and capability acquisition specialist",
        }
        res = []
        # Sort based on self._creators keys (all 13 agents)
        keys = self._creators.keys() if hasattr(self, "_creators") and self._creators else self.agents.keys()
        for name in sorted(keys):
            agent = self.agents.get(name)
            res.append({
                "name": name,
                "description": agent.description if agent else descriptions.get(name, "Specialist agent"),
                "task_count": agent.task_count if agent else 0,
                "conversation_length": len(agent.conversation_history) if agent else 0,
            })
        return res

    def get_agent_status(self, agent_name: str) -> Optional[dict[str, Any]]:
        agent = self.agents.get(agent_name)
        return agent.get_status() if agent else None

    def reset_agent(self, agent_name: str) -> str:
        agent = self.agents.get(agent_name)
        if not agent:
            return f"Agent '{agent_name}' not found."
        agent.reset_conversation()
        return f"Conversation history for '{agent_name}' cleared."

    async def _on_delegate_event(self, event):
        """Handle agent.delegate events from the event bus."""
        agent_name = event.data.get("agent_name", "")
        task = event.data.get("task", "")
        context = event.data.get("context", "")
        result = await self.delegate(agent_name, task, context=context)
        if self.bus:
            await self.bus.emit("agent.delegated_response", "agent_manager", {
                "agent_name": agent_name,
                "task": task,
                "result": result,
            })
