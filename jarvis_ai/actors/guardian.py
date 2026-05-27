from jarvis_ai.system_logger import trace_class
import asyncio
import logging
from typing import Optional

from jarvis_ai.interfaces.actor import IActor
from jarvis_ai.bus import EventBus, Event
from jarvis_ai.config import Settings
from jarvis_ai.interfaces.memory import IMemoryStore
from jarvis_ai.interfaces.tools import IToolRegistry

@trace_class
class GuardianActor(IActor):
    def __init__(self, settings: Settings, tools: IToolRegistry, memory: IMemoryStore, backend: object):
        self.settings = settings
        self.guardian = None
        self._bus: Optional[EventBus] = None

        # Only create SystemGuardian and register tools if guardian is enabled
        if settings.enable_guardian:
            try:
                from jarvis_ai.guardian import SystemGuardian, enhance_tools_with_guardian_capabilities
                self.guardian = SystemGuardian(settings, tools, memory)
                self.guardian.backend = backend
                enhance_tools_with_guardian_capabilities(tools, self.guardian)
            except Exception as e:
                logging.warning(f"Failed to initialize guardian: {e}")

    @property
    def name(self) -> str:
        return "GuardianActor"

    async def start(self, bus: EventBus) -> None:
        self._bus = bus
        if self.settings.enable_guardian and self.guardian:
            asyncio.create_task(self.guardian.start_monitoring())
            logging.info("GuardianActor started monitoring.")

    async def stop(self) -> None:
        if self.settings.enable_guardian and self.guardian:
            await self.guardian.stop_monitoring()
            logging.info("GuardianActor stopped monitoring.")
