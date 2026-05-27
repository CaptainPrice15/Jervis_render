from jarvis_ai.system_logger import trace_class
import asyncio
import logging
from typing import Optional

from jarvis_ai.interfaces.actor import IActor
from jarvis_ai.bus import EventBus, Event
from jarvis_ai.orchestrator import ActionOrchestrator
from jarvis_ai.interfaces.memory import IMemoryStore
from jarvis_ai.orchestrator.action import JarvisAction

@trace_class
class OrchestratorActor(IActor):
    def __init__(self, memory: IMemoryStore):
        self.orchestrator = ActionOrchestrator(memory)
        self._bus: Optional[EventBus] = None

    @property
    def name(self) -> str:
        return "OrchestratorActor"

    async def start(self, bus: EventBus) -> None:
        self._bus = bus
        self._bus.subscribe("THREAT_DETECTED", self._on_threat_detected)
        self._bus.subscribe("action.submit", self._on_action_submit)
        self._bus.subscribe("orchestrator.approve", self._on_approve)
        self._bus.subscribe("orchestrator.reject", self._on_reject)
        self._bus.subscribe("orchestrator.revert", self._on_revert)
        self._bus.subscribe("orchestrator.request_pending_summary", self._on_summary_req)
        logging.info("OrchestratorActor started.")

    async def stop(self) -> None:
        if self._bus:
            self._bus.unsubscribe("THREAT_DETECTED", self._on_threat_detected)
            self._bus.unsubscribe("action.submit", self._on_action_submit)
            self._bus.unsubscribe("orchestrator.approve", self._on_approve)
            self._bus.unsubscribe("orchestrator.reject", self._on_reject)
            self._bus.unsubscribe("orchestrator.revert", self._on_revert)
            self._bus.unsubscribe("orchestrator.request_pending_summary", self._on_summary_req)
        logging.info("OrchestratorActor stopped.")

    async def _on_threat_detected(self, event: Event) -> None:
        try:
            await self.orchestrator.handle_threat_event(event)
        except Exception as e:
            logging.error(f"OrchestratorActor error handling threat: {e}")

    async def _on_action_submit(self, event: Event) -> None:
        action: Optional[JarvisAction] = event.data.get("action")
        if action:
            res = await self.orchestrator.submit_action(action)
            await self._bus.emit("assistant.response", self.name, {"chunk": f"\nSystem: {res}"})

    async def _on_approve(self, event: Event) -> None:
        action_id = event.data.get("action_id")
        if action_id is not None:
            res = await self.orchestrator.approve_action(action_id)
            await self._bus.emit("assistant.response", self.name, {"chunk": f"\nSystem: {res}"})

    async def _on_reject(self, event: Event) -> None:
        action_id = event.data.get("action_id")
        if action_id is not None:
            res = await self.orchestrator.reject_action(action_id)
            await self._bus.emit("assistant.response", self.name, {"chunk": f"\nSystem: {res}"})

    async def _on_revert(self, event: Event) -> None:
        res = await self.orchestrator.revert_last_action()
        await self._bus.emit("assistant.response", self.name, {"chunk": f"\nSystem: {res}"})

    async def _on_summary_req(self, event: Event) -> None:
        summary = self.orchestrator.get_pending_summary()
        if summary:
            await self._bus.emit("assistant.response", self.name, {"chunk": f"\n\n{summary}"})
