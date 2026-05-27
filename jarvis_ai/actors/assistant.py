from __future__ import annotations
from jarvis_ai.system_logger import trace_class
import asyncio
import logging
from typing import Any, Dict, Optional

from jarvis_ai.interfaces.actor import IActor
from jarvis_ai.bus import EventBus, Event
from jarvis_ai.assistant import JarvisAssistant
from jarvis_ai.config import Settings
from jarvis_ai.interfaces.memory import IMemoryStore
from jarvis_ai.interfaces.tools import IToolRegistry
from jarvis_ai.term import dim

GREETING_TIMEOUT = 5.0
WELLNESS_COOLDOWN = 120.0

@trace_class
class AssistantActor(IActor):
    def __init__(self, settings: Settings, memory: IMemoryStore, tools: IToolRegistry, backend: object, fallback_backend: object, cloud_backend: object, agent_manager: object = None):
        self.settings = settings
        self.memory = memory
        self.tools = tools
        self.backend = backend
        self.fallback_backend = fallback_backend
        self.cloud_backend = cloud_backend
        self.agent_manager = agent_manager
        self.assistant: Optional[JarvisAssistant] = None
        self._bus: Optional[EventBus] = None
        self._latest_life_state: Dict[str, Any] = {}
        self._latest_relationship: Dict[str, Any] = {}
        self._greeting_sent: bool = False
        self._last_wellness_alert: float = 0.0

    @property
    def name(self) -> str:
        return "AssistantActor"

    async def start(self, bus: EventBus) -> None:
        self._bus = bus
        self.assistant = JarvisAssistant(
            settings=self.settings,
            memory=self.memory,
            tools=self.tools,
            backend=self.backend,
            fallback_backend=self.fallback_backend,
            cloud_backend=self.cloud_backend,
            bus=self._bus,
            life_state=self._latest_life_state,
            relationship_state=self._latest_relationship,
        )
        self.assistant.agent_manager = self.agent_manager
        self._bus.subscribe("user.input", self._on_user_input)
        self._bus.subscribe("system.startup", self._on_startup)
        self._bus.subscribe("life.state_changed", self._on_life_state_changed)
        self._bus.subscribe("relationship.state_changed", self._on_relationship_state_changed)
        self._bus.subscribe("wellness.break_due", self._on_wellness_alert)
        self._bus.subscribe("wellness.eye_strain_alert", self._on_wellness_alert)
        self._bus.subscribe("wellness.sleep_advisory", self._on_wellness_alert)
        self._bus.subscribe("wellness.stress_alert", self._on_wellness_alert)

    async def stop(self) -> None:
        if self._bus:
            self._bus.unsubscribe("user.input", self._on_user_input)
            self._bus.unsubscribe("system.startup", self._on_startup)
            self._bus.unsubscribe("life.state_changed", self._on_life_state_changed)
            self._bus.unsubscribe("relationship.state_changed", self._on_relationship_state_changed)
            self._bus.unsubscribe("wellness.break_due", self._on_wellness_alert)
            self._bus.unsubscribe("wellness.eye_strain_alert", self._on_wellness_alert)
            self._bus.unsubscribe("wellness.sleep_advisory", self._on_wellness_alert)
            self._bus.unsubscribe("wellness.stress_alert", self._on_wellness_alert)

    async def _on_life_state_changed(self, event: Event) -> None:
        state = event.data.get("state", {})
        if state:
            self._latest_life_state.update(state)
            if self.assistant:
                self.assistant.life_state = self._latest_life_state

        delta = event.data.get("delta", [])
        if not self._greeting_sent and "system_startup" in delta:
            await self._send_greeting()

    async def _on_relationship_state_changed(self, event: Event) -> None:
        state = event.data.get("state", {})
        if state:
            self._latest_relationship.update(state)
            if self.assistant:
                self.assistant.relationship_state = self._latest_relationship

        delta = event.data.get("delta", [])
        if not self._greeting_sent and "system_startup" in delta:
            await self._send_greeting()

    async def _on_startup(self, event: Event) -> None:
        if not self.settings.enable_life_context:
            await self._send_greeting()
        else:
            async def fallback_greeting():
                await asyncio.sleep(GREETING_TIMEOUT)
                if not self._greeting_sent:
                    await self._send_greeting()
            asyncio.create_task(fallback_greeting())

    async def _on_wellness_alert(self, event: Event) -> None:
        if not self._greeting_sent:
            return  # defer until greeting is displayed

        now = __import__("time").time()
        if now - self._last_wellness_alert < WELLNESS_COOLDOWN:
            return
        self._last_wellness_alert = now

        message = event.data.get("message", "")
        if message and self._bus:
            await self._bus.emit("assistant.response", self.name, {
                "chunk": f"\n{dim(message)}",
            })
            await self._bus.emit("assistant.response_completed", self.name)

    def _get_time_of_day_greeting(self, time_of_day: str, nickname: str) -> str:
        if time_of_day == "morning_routine":
            return f"Good morning, {nickname}."
        elif time_of_day == "lunch":
            return f"Good afternoon, {nickname}."
        elif time_of_day == "afternoon":
            return f"Hello {nickname}."
        elif time_of_day == "evening":
            return f"Good evening, {nickname}."
        elif time_of_day == "wind_down":
            return f"Evening, {nickname}."
        elif time_of_day == "night":
            return f"Working late, {nickname}?"
        else:
            from datetime import datetime
            hour = datetime.now().hour
            if 5 <= hour < 12:
                return f"Good morning, {nickname}."
            elif 12 <= hour < 14:
                return f"Good afternoon, {nickname}."
            elif 14 <= hour < 18:
                return f"Hello {nickname}."
            elif 18 <= hour < 21:
                return f"Good evening, {nickname}."
            elif 21 <= hour < 23:
                return f"Evening, {nickname}."
            else:
                return f"Working late, {nickname}?"

    async def _send_greeting(self) -> None:
        if self._greeting_sent:
            return
        self._greeting_sent = True

        owner = self.settings.owner_name
        if not owner:
            owner = self.memory.get_profile_value("name", "Boss")
        rs = self._latest_relationship
        ls = self._latest_life_state
        time_of_day = ls.get("time_of_day", "")
        system_health = ls.get("system_health", "")
        nickname = rs.get("nickname") or owner
        style = rs.get("banter_style", "formal")

        base = self._get_time_of_day_greeting(time_of_day, nickname)

        health_warning = ""
        if system_health and system_health not in ("healthy", "HEALTHY"):
            health_warning = f" [{system_health}]"

        if style == "witty":
            greeting = f"{base}{health_warning} Ready when you are."
        elif style == "sarcastic":
            greeting = f"{base}{health_warning} I suppose you want something."
        elif style == "friendly":
            greeting = f"{base}{health_warning} I'm online and ready. How can I help?"
        else:
            greeting = f"{base}{health_warning} I'm online and ready."

        if self._bus:
            await self._bus.emit("assistant.response", self.name, {"chunk": greeting, "is_greeting": True})
            await self._bus.emit("assistant.response_completed", self.name)
            await self._bus.emit("greeting.ready", self.name, {})

        # Voice greeting based on time of day and system health
        if getattr(self.settings, "enable_voice_greeting", True):
            try:
                from jarvis_ai.voice import VoiceConfig, get_voice_instance
                import threading

                voice_config = VoiceConfig(
                    rate=self.settings.voice_rate,
                    voice_id=self.settings.voice_id,
                    tts_engine=self.settings.voice_tts_engine,
                    whisper_model=self.settings.voice_whisper_model,
                    language=self.settings.voice_language,
                    noise_suppression=self.settings.voice_noise_suppression,
                    vad_threshold=self.settings.voice_vad_threshold,
                )
                voice_io = get_voice_instance(voice_config)
                if voice_io and voice_io.can_speak:
                    speak_text = greeting
                    if "[degraded]" in speak_text:
                        speak_text = speak_text.replace(" [degraded]", ". Note, system health is degraded.")
                    elif "[critical]" in speak_text:
                        speak_text = speak_text.replace(" [critical]", ". Warning, system health is critical!")
                    
                    threading.Thread(target=voice_io.speak, args=(speak_text,), daemon=True).start()
                    self._voice_io_greeting = voice_io
            except Exception as e:
                logging.warning(f"Voice greeting failed: {e}")

    async def _on_user_input(self, event: Event) -> None:
        text = event.data.get("text", "")
        if not text:
            return
        try:
            async for chunk in self.assistant.reply_stream(text):
                await self._bus.emit("assistant.response", self.name, {"chunk": chunk})
        except Exception as e:
            logging.error(f"Error processing reply: {e}")
            await self._bus.emit("assistant.response", self.name, {"chunk": f"\nError: {e}"})
        await self._bus.emit("assistant.response_completed", self.name)
