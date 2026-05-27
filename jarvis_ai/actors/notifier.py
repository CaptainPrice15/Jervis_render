from __future__ import annotations
from jarvis_ai.system_logger import trace_class

import logging
from typing import Optional

from jarvis_ai.interfaces.actor import IActor
from jarvis_ai.bus import EventBus, Event
from jarvis_ai.notifications import send_notification


@trace_class
class NotificationActor(IActor):
    def __init__(self) -> None:
        self._bus: Optional[EventBus] = None

    @property
    def name(self) -> str:
        return "NotificationActor"

    async def start(self, bus: EventBus) -> None:
        self._bus = bus
        self._bus.subscribe("wellness.break_due", self._on_alert)
        self._bus.subscribe("wellness.eye_strain_alert", self._on_alert)
        self._bus.subscribe("wellness.sleep_advisory", self._on_alert)
        self._bus.subscribe("wellness.stress_alert", self._on_alert)
        self._bus.subscribe("guardian.threat_detected", self._on_threat)

    async def stop(self) -> None:
        if self._bus:
            self._bus.unsubscribe("wellness.break_due", self._on_alert)
            self._bus.unsubscribe("wellness.eye_strain_alert", self._on_alert)
            self._bus.unsubscribe("wellness.sleep_advisory", self._on_alert)
            self._bus.unsubscribe("wellness.stress_alert", self._on_alert)
            self._bus.unsubscribe("guardian.threat_detected", self._on_threat)

    async def _on_alert(self, event: Event) -> None:
        title = event.topic.replace("wellness.", "").replace("_", " ").title()
        message = event.data.get("message", "")
        if message:
            send_notification(title, message)

    async def _on_threat(self, event: Event) -> None:
        threat = event.data.get("threat", {})
        if isinstance(threat, dict):
            title = f"Threat: {threat.get('type', 'unknown')}"
            message = threat.get("description", "")
        else:
            title = "Security Threat"
            message = str(threat)
        send_notification(title, message)
