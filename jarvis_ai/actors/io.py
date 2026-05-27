from __future__ import annotations
from jarvis_ai.system_logger import trace_class

import asyncio
import sys
from typing import Optional
import os

try:
    import readline
except ImportError:
    readline = None

from jarvis_ai.interfaces.actor import IActor
from jarvis_ai.bus import EventBus, Event
from jarvis_ai.voice import VoiceConfig, VoiceIO, get_voice_instance
from jarvis_ai.config import Settings
from jarvis_ai.term import header, footer, prompt, dim

@trace_class
class TextIOActor(IActor):
    def __init__(self, settings: Optional[Settings] = None):
        self._bus: Optional[EventBus] = None
        self._running = False
        self._response_event = asyncio.Event()
        self._response_event.set()
        self._has_output = False
        self._greeting_ready = False
        self.settings = settings
        self.voice = None
        self._voice_config = None
        self._current_sentence = ""

        # Store voice config for lazy-loading if settings are provided
        if self.settings:
            try:
                self._voice_config = VoiceConfig(
                    rate=self.settings.voice_rate,
                    voice_id=self.settings.voice_id,
                    tts_engine=self.settings.voice_tts_engine,
                    whisper_model=self.settings.voice_whisper_model,
                    language=self.settings.voice_language,
                    noise_suppression=self.settings.voice_noise_suppression,
                    vad_threshold=self.settings.voice_vad_threshold,
                )
            except Exception as e:
                import logging
                logging.warning(f"Voice config caching failed in TextIOActor: {e}")

        # Persistent CLI command history setup (Cap at 50)
        self._history_file = None
        if readline:
            try:
                base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
                storage_dir = os.path.join(base_dir, "storage")
                os.makedirs(storage_dir, exist_ok=True)
                self._history_file = os.path.join(storage_dir, "cli_history.txt")

                readline.set_history_length(50)
                if os.path.exists(self._history_file):
                    readline.read_history_file(self._history_file)
            except Exception:
                import logging
                logging.exception("Failed to initialize CLI command history")

    def get_voice(self) -> Optional[VoiceIO]:
        """Lazy-loads and registers the shared VoiceIO singleton on demand."""
        if self.voice is None and self._voice_config is not None:
            try:
                self.voice = get_voice_instance(self._voice_config)
            except Exception as e:
                import logging
                logging.warning(f"Lazy Voice output initialization failed in TextIOActor: {e}")
        return self.voice

    @property
    def name(self) -> str:
        return "TextIOActor"

    async def start(self, bus: EventBus) -> None:
        self._bus = bus
        self._running = True
        self._bus.subscribe("assistant.response", self._handle_response)
        self._bus.subscribe("assistant.response_completed", self._handle_response_completed)
        self._bus.subscribe("greeting.ready", self._on_greeting_ready)
        print(header())
        asyncio.create_task(self._input_loop())

    async def stop(self) -> None:
        self._running = False
        self._response_event.set()
        self._greeting_ready = True
        if self._bus:
            self._bus.unsubscribe("assistant.response", self._handle_response)
            self._bus.unsubscribe("assistant.response_completed", self._handle_response_completed)
            self._bus.unsubscribe("greeting.ready", self._on_greeting_ready)
        print()

    def _on_greeting_ready(self, event: Event) -> None:
        self._greeting_ready = True

    def _handle_response(self, event: Event) -> None:
        chunk = event.data.get("chunk", "")
        is_greeting = event.data.get("is_greeting", False)
        if chunk:
            self._has_output = True
        print(chunk, end="", flush=True)

        voice = self.get_voice()
        if voice and voice.can_speak and not is_greeting:
            self._current_sentence += chunk
            if any(p in chunk for p in ".!?\n"):
                voice.speak(self._current_sentence.strip())
                self._current_sentence = ""

    def _handle_response_completed(self, event: Event) -> None:
        is_greeting = event.data.get("is_greeting", False)
        if self._has_output:
            print()
            self._has_output = False

        voice = self.get_voice()
        if voice and voice.can_speak and not is_greeting:
            if self._current_sentence.strip():
                voice.speak(self._current_sentence.strip())
            self._current_sentence = ""

        self._response_event.set()

    async def _input_loop(self) -> None:
        # Wait for greeting before showing prompt (with timeout)
        for _ in range(200):  # 20s max wait
            if self._running and self._greeting_ready:
                break
            await asyncio.sleep(0.1)

        while self._running:
            await self._response_event.wait()
            if not self._running:
                break

            try:
                user_input = await asyncio.to_thread(lambda: input(prompt()))
                if not self._running:
                    break
                stripped = user_input.strip()
                
                # Save non-empty commands to history file
                if stripped and readline and self._history_file:
                    try:
                        readline.write_history_file(self._history_file)
                    except Exception:
                        pass

                if stripped.lower() in {"exit", "quit"}:
                    print(footer("bye"))
                    owner = self.settings.owner_name if self.settings else "Boss"
                    voice = self.get_voice()
                    if voice and voice.can_speak:
                        voice.speak(f"Goodbye, {owner}.")
                    await self._bus.emit("system.shutdown", self.name)
                    break
                if not stripped:
                    continue

                self._response_event.clear()

                # Speak dynamic voice acknowledgement
                voice = self.get_voice()
                if voice and voice.can_speak:
                    import random
                    acks = [
                        "Working on it, Boss.",
                        "Right away, Boss.",
                        "On it, Boss.",
                        "Checking that for you.",
                        "Processing your request, Boss."
                    ]
                    voice.speak(random.choice(acks))

                await self._bus.emit("user.input", self.name, {"text": user_input})
            except (EOFError, KeyboardInterrupt):
                print(footer("bye"))
                owner = self.settings.owner_name if self.settings else "Boss"
                voice = self.get_voice()
                if voice and voice.can_speak:
                    voice.speak(f"Goodbye, {owner}.")
                await self._bus.emit("system.shutdown", self.name)
                break


@trace_class
class VoiceIOActor(IActor):
    def __init__(self, voice: VoiceIO, settings: Optional[Settings] = None):
        self._bus: Optional[EventBus] = None
        self._running = False
        self._response_event = asyncio.Event()
        self._response_event.set()
        self._greeting_ready = False
        self.voice = voice
        self.settings = settings
        self._current_sentence = ""

    @property
    def name(self) -> str:
        return "VoiceIOActor"

    async def start(self, bus: EventBus) -> None:
        self._bus = bus
        self._running = True
        self._bus.subscribe("assistant.response", self._handle_response)
        self._bus.subscribe("assistant.response_completed", self._handle_response_completed)
        self._bus.subscribe("greeting.ready", self._on_greeting_ready)
        print("Jarvis voice mode online.")
        asyncio.create_task(self._input_loop())

    async def stop(self) -> None:
        self._running = False
        self._response_event.set()
        self._greeting_ready = True
        if self._bus:
            self._bus.unsubscribe("assistant.response", self._handle_response)
            self._bus.unsubscribe("assistant.response_completed", self._handle_response_completed)
            self._bus.unsubscribe("greeting.ready", self._on_greeting_ready)
        self.voice.shutdown()
        print()

    def _on_greeting_ready(self, event: Event) -> None:
        self._greeting_ready = True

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

    async def _input_loop(self) -> None:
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
                    continue

                print(f"You said: {spoken}")
                if spoken.lower() in {"exit", "quit"}:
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
