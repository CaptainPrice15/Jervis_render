from __future__ import annotations
from jarvis_ai.system_logger import trace_class

import logging
from typing import Optional

from jarvis_ai.interfaces.actor import IActor
from jarvis_ai.bus import EventBus, Event
from jarvis_ai.config import Settings
from jarvis_ai.interfaces.memory import IMemoryStore
from jarvis_ai.wellness import WellnessMonitor

logger = logging.getLogger(__name__)


@trace_class
class WellnessActor(IActor):
    """
    Actor wrapper for the WellnessMonitor.
    Subscribes to life state for enrichment and emits
    wellness advisory events.
    """

    def __init__(self, settings: Settings, memory: IMemoryStore):
        self.settings = settings
        self.memory = memory
        self.monitor: Optional[WellnessMonitor] = None
        self._bus: Optional[EventBus] = None

    @property
    def name(self) -> str:
        return "WellnessActor"

    async def start(self, bus: EventBus) -> None:
        self._bus = bus
        self.monitor = WellnessMonitor(self.settings, self.memory, bus=self._bus)

        self._bus.subscribe("life.state_changed", self._on_life_state)
        self._bus.subscribe("system.startup", self._on_startup)
        self._bus.subscribe("wellness.acknowledge_break", self._on_break_acknowledged)

        await self.monitor.start()
        logger.info("WellnessActor started.")

    async def stop(self) -> None:
        if self.monitor:
            await self.monitor.stop()
        if self._bus:
            self._bus.unsubscribe("life.state_changed", self._on_life_state)
            self._bus.unsubscribe("system.startup", self._on_startup)
            self._bus.unsubscribe("wellness.acknowledge_break", self._on_break_acknowledged)
        logger.info("WellnessActor stopped.")

    async def _on_startup(self, event: Event) -> None:
        if self.monitor:
            state = self.monitor.get_state()
            await self._bus.emit("wellness.initialized", self.name, {
                "state": state.to_dict(),
            })

    async def _on_life_state(self, event: Event) -> None:
        state = event.data.get("state", {})
        if state and self.monitor:
            self.monitor.consume_life_state(state)

    async def _on_break_acknowledged(self, event: Event) -> None:
        if self.monitor:
            self.monitor.mark_break_taken()

    def get_monitor(self) -> Optional[WellnessMonitor]:
        return self.monitor
