from __future__ import annotations
from jarvis_ai.system_logger import trace_class

import logging
from typing import Optional

from jarvis_ai.interfaces.actor import IActor
from jarvis_ai.bus import EventBus, Event
from jarvis_ai.config import Settings
from jarvis_ai.interfaces.memory import IMemoryStore
from jarvis_ai.life_context import LifeContextEngine

logger = logging.getLogger(__name__)


@trace_class
class LifeActor(IActor):
    """
    Actor wrapper for the LifeContextEngine.
    Subscribes to guardian and ambient events to enrich life state,
    and exposes the life context to other actors via the bus.
    """

    def __init__(self, settings: Settings, memory: IMemoryStore):
        self.settings = settings
        self.memory = memory
        self.engine: Optional[LifeContextEngine] = None
        self._bus: Optional[EventBus] = None

    @property
    def name(self) -> str:
        return "LifeActor"

    async def start(self, bus: EventBus) -> None:
        self._bus = bus
        self.engine = LifeContextEngine(self.settings, self.memory, bus=self._bus)

        # Subscribe to enriching events
        self._bus.subscribe("guardian.threat_detected", self._on_threat)
        self._bus.subscribe("ambient.context_changed", self._on_ambient_change)
        self._bus.subscribe("user.input", self._on_user_input)
        self._bus.subscribe("system.startup", self._on_startup)
        self._bus.subscribe("life.acknowledge_break", self._on_break_acknowledged)

        await self.engine.start()
        logger.info("LifeActor started.")

    async def stop(self) -> None:
        if self.engine:
            await self.engine.stop()
        if self._bus:
            self._bus.unsubscribe("guardian.threat_detected", self._on_threat)
            self._bus.unsubscribe("ambient.context_changed", self._on_ambient_change)
            self._bus.unsubscribe("user.input", self._on_user_input)
            self._bus.unsubscribe("system.startup", self._on_startup)
            self._bus.unsubscribe("life.acknowledge_break", self._on_break_acknowledged)
        logger.info("LifeActor stopped.")

    async def _on_startup(self, event: Event) -> None:
        # Emit initial life state once engine has had a chance to evaluate
        if self.engine:
            state = self.engine.get_state()
            await self._bus.emit("life.state_changed", self.name, {
                "state": state.to_dict(),
                "delta": ["system_startup"],
            })

    async def _on_threat(self, event: Event) -> None:
        threat_type = event.data.get("threat_type", "unknown")
        if self.engine:
            self.engine.record_stress_signal(source=f"guardian:{threat_type}")

    async def _on_ambient_change(self, event: Event) -> None:
        # Force an early re-evaluation when ambient context changes
        if self.engine:
            await self.engine._evaluate()

    async def _on_user_input(self, event: Event) -> None:
        # User interaction resets some proactive timers and provides engagement signal
        if self.engine:
            state = self.engine.get_state()
            # If user talks to us during a break recommendation, they are effectively taking a mental break
            if state.break_needed:
                self.engine.mark_break_taken()

    async def _on_break_acknowledged(self, event: Event) -> None:
        if self.engine:
            self.engine.mark_break_taken()

    def get_engine(self) -> Optional[LifeContextEngine]:
        return self.engine
