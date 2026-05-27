from __future__ import annotations
from jarvis_ai.system_logger import trace_class

import logging
from typing import Optional

from jarvis_ai.interfaces.actor import IActor
from jarvis_ai.bus import EventBus, Event
from jarvis_ai.config import Settings
from jarvis_ai.interfaces.memory import IMemoryStore
from jarvis_ai.relationship import RelationshipMemory

logger = logging.getLogger(__name__)


@trace_class
class RelationshipActor(IActor):
    """
    Actor wrapper for RelationshipMemory.
    Listens to user input to classify emotion and evolve the relationship.
    """

    def __init__(self, settings: Settings, memory: IMemoryStore):
        self.settings = settings
        self.memory = memory
        self.relationship: Optional[RelationshipMemory] = None
        self._bus: Optional[EventBus] = None

    @property
    def name(self) -> str:
        return "RelationshipActor"

    async def start(self, bus: EventBus) -> None:
        self._bus = bus
        self.relationship = RelationshipMemory(self.settings, self.memory, bus=self._bus)

        self._bus.subscribe("user.input", self._on_user_input)
        self._bus.subscribe("system.startup", self._on_startup)

        await self.relationship.start()
        logger.info("RelationshipActor started.")

    async def stop(self) -> None:
        if self.relationship:
            await self.relationship.stop()
        if self._bus:
            self._bus.unsubscribe("user.input", self._on_user_input)
            self._bus.unsubscribe("system.startup", self._on_startup)
        logger.info("RelationshipActor stopped.")

    async def _on_startup(self, event: Event) -> None:
        if self.relationship:
            state = self.relationship.get_state()
            await self._bus.emit("relationship.state_changed", self.name, {
                "state": state.to_dict(),
            })

    async def _on_user_input(self, event: Event) -> None:
        text = event.data.get("text", "")
        if not text or not self.relationship:
            return
        self.relationship.record_interaction(text, "")

        # Emit emotion update
        state = self.relationship.get_state()
        await self._bus.emit("relationship.state_changed", self.name, {
            "state": state.to_dict(),
            "emotion": state.current_user_emotion,
        })

    def get_relationship(self) -> Optional[RelationshipMemory]:
        return self.relationship
