from __future__ import annotations
from jarvis_ai.system_logger import trace_class

import asyncio
import logging
from typing import Optional

from jarvis_ai.interfaces.actor import IActor
from jarvis_ai.bus import EventBus, Event
from jarvis_ai.voice import VoiceIO
from jarvis_ai.hotword import HotwordDetector
from jarvis_ai.config import Settings


@trace_class
class HotwordIOActor(IActor):
    def __init__(self, voice: VoiceIO, detector: HotwordDetector, settings: Optional[Settings] = None):
        self._bus: Optional[EventBus] = None
        self._running = False
        self._response_event = asyncio.Event()
        self._response_event.set()
        self._greeting_ready = False
        self.voice = voice
        self.detector = detector
        self.settings = settings
        self._current_sentence = ""

    @property
    def name(self) -> str:
        return "HotwordIOActor"

    async def start(self, bus: EventBus) -> None:
        self._bus = bus
        self._running = True
        self._bus.subscribe("assistant.response", self._handle_response)
        self._bus.subscribe("assistant.response_completed", self._handle_response_completed)
        self._bus.subscribe("greeting.ready", self._on_greeting_ready)
        print("Jarvis always-on mode online. Say 'Hey Jarvis' to activate.")
        self.detector.set_callback(self._on_hotword)
        self.detector.start()
        asyncio.create_task(self._listen_loop())

    async def stop(self) -> None:
        self._running = False
        self._response_event.set()
        self._greeting_ready = True
        self.detector.stop()
        self.voice.shutdown()
        if self._bus:
            self._bus.unsubscribe("assistant.response", self._handle_response)
            self._bus.unsubscribe("assistant.response_completed", self._handle_response_completed)
            self._bus.unsubscribe("greeting.ready", self._on_greeting_ready)
        print()

    def _on_greeting_ready(self, event: Event) -> None:
        self._greeting_ready = True

    def _on_hotword(self) -> None:
        asyncio.run_coroutine_threadsafe(self._activate(), asyncio.get_event_loop())

    async def _activate(self) -> None:
        print("\n*Hey Jarvis detected*")
        self._response_event.clear()
        if self._bus:
            await self._bus.emit("hotword.detected", self.name, {})

    def _handle_response(self, event: Event) -> None:
        chunk = event.data.get("chunk", "")
        is_greeting = event.data.get("is_greeting", False)
        print(chunk, end="", flush=True)
        if not is_greeting:
            self._current_sentence += chunk
            if any(p in chunk for p in ".!?\n"):
                self.voice.speak(self._current_sentence.strip())
                self._current_sentence = ""

    def _handle_response_completed(self, event: Event) -> None:
        is_greeting = event.data.get("is_greeting", False)
        if not is_greeting and self._current_sentence.strip():
            self.voice.speak(self._current_sentence.strip())
        self._current_sentence = ""
        print()
        self._response_event.set()

    async def _listen_loop(self) -> None:
        for _ in range(200):
            if self._running and self._greeting_ready:
                break
            await asyncio.sleep(0.1)

        while self._running:
            await self._response_event.wait()
            if not self._running:
                break

            print("\nListening...", end="", flush=True)
            try:
                def _on_partial(text: str) -> None:
                    print(f"\rListening... {text}", end="", flush=True)

                spoken = await self.voice.listen(on_partial=_on_partial)
                if not self._running:
                    break
                if not spoken:
                    self._response_event.set()
                    continue

                print(f"You said: {spoken}")
                if spoken.lower() in {"exit", "quit", "stop listening"}:
                    owner = self.settings.owner_name if self.settings else "Boss"
                    if self.voice and self.voice.can_speak:
                        self.voice.speak(f"Goodbye, {owner}.")
                    await self._bus.emit("system.shutdown", self.name)
                    break

                self._response_event.clear()
                
                # Speak dynamic voice acknowledgement
                import random
                acks = [
                    "Working on it, Boss.",
                    "Right away, Boss.",
                    "On it, Boss.",
                    "Checking that for you.",
                    "Processing your request, Boss."
                ]
                self.voice.speak(random.choice(acks))

                print("Jarvis: ", end="", flush=True)
                await self._bus.emit("user.input", self.name, {"text": spoken})
            except Exception:
                await self._bus.emit("system.shutdown", self.name)
                break
