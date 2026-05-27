from jarvis_ai.system_logger import trace_class
import asyncio
import logging
from typing import Optional

from jarvis_ai.interfaces.actor import IActor
from jarvis_ai.bus import EventBus, Event
from jarvis_ai.autonomy.manager import AutonomyManager
from jarvis_ai.config import Settings
from jarvis_ai.interfaces.memory import IMemoryStore
from jarvis_ai.interfaces.tools import IToolRegistry

@trace_class
class AutonomyActor(IActor):
    def __init__(self, settings: Settings, memory: IMemoryStore, tools: IToolRegistry, backend: object, agent_manager: object = None):
        self.settings = settings
        self.memory = memory
        self.tools = tools
        self.backend = backend
        self.agent_manager = agent_manager
        self._bus: Optional[EventBus] = None
        self.autonomy = AutonomyManager(settings, memory, tools, backend, agent_manager=agent_manager)
        self.swarm = None

    @property
    def name(self) -> str:
        return "AutonomyActor"

    async def start(self, bus: EventBus) -> None:
        self._bus = bus
        self.autonomy = AutonomyManager(self.settings, self.memory, self.tools, self.backend, bus=bus, agent_manager=self.agent_manager)
        self.swarm = self.autonomy.swarm
        self._bus.subscribe("autonomy.start_goal", self._on_start_goal)
        if self.settings.enable_autonomy:
            asyncio.create_task(self.autonomy.start())
            logging.info("AutonomyActor started loops.")

    async def stop(self) -> None:
        if self._bus:
            self._bus.unsubscribe("autonomy.start_goal", self._on_start_goal)
        if self.settings.enable_autonomy:
            await self.autonomy.stop()
            logging.info("AutonomyActor stopped loops.")

    async def _on_start_goal(self, event: Event) -> None:
        goal = event.data.get("goal")
        if goal:
            res = await self.autonomy.executor.start_goal(goal)
            await self._bus.emit("assistant.response", self.name, {"chunk": f"\nSystem: {res}"})
