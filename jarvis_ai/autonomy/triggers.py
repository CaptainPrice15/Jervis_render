from __future__ import annotations
from jarvis_ai.system_logger import trace_class

import asyncio
import logging
import os
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Optional

from jarvis_ai.bus import EventBus
from jarvis_ai.config import Settings


@trace_class
class FileWatcherTrigger:
    """Polls files/directories for changes and emits events on EventBus."""
    def __init__(self, bus: EventBus, settings: Settings):
        self.bus = bus
        self.running = False
        self._watched: dict[str, float] = {}
        self._task: Optional[asyncio.Task] = None

    def watch(self, path: str) -> None:
        resolved = str(Path(path).resolve())
        mtime = self._get_mtime(resolved)
        if mtime is not None:
            self._watched[resolved] = mtime

    def unwatch(self, path: str) -> None:
        resolved = str(Path(path).resolve())
        self._watched.pop(resolved, None)

    def _get_mtime(self, resolved: str) -> Optional[float]:
        try:
            return os.path.getmtime(resolved)
        except OSError:
            return None

    async def _poll_loop(self) -> None:
        while self.running:
            for path, last_mtime in list(self._watched.items()):
                current_mtime = self._get_mtime(path)
                if current_mtime is not None and current_mtime != last_mtime:
                    self._watched[path] = current_mtime
                    name = os.path.basename(path)
                    await self.bus.emit("file.changed", "file_watcher", {
                        "path": path,
                        "name": name,
                        "timestamp": datetime.now().isoformat(),
                    })
                    self._on_change(path)
            await asyncio.sleep(2)

    def _on_change(self, path: str) -> None:
        pass

    async def start(self) -> None:
        if self.running:
            return
        self.running = True
        self._task = asyncio.create_task(self._poll_loop())

    async def stop(self) -> None:
        self.running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass


ReactiveHandler = Callable[[dict[str, Any]], str | None]


@trace_class
class EventDrivenTrigger:
    """Reactive trigger that runs an LLM callback when a topic fires.

    The handler receives event data and should return an instruction string
    (or None to ignore). The returned instruction gets emitted as a
    ``trigger.fired`` event for the assistant to consume.
    """
    def __init__(self, bus: EventBus, backend: object, settings: Settings):
        self.bus = bus
        self.backend = backend
        self.settings = settings
        self._handlers: dict[str, list[ReactiveHandler]] = {}
        self._sub_token: Optional[str] = None

    def on(self, topic: str, handler: ReactiveHandler) -> None:
        self._handlers.setdefault(topic, []).append(handler)

    def _make_callback(self, topic: str, handler: ReactiveHandler):
        async def callback(event) -> None:
            try:
                result = handler(event.data)
                if result:
                    await self.bus.emit("trigger.fired", "event_driven_trigger", {
                        "topic": topic,
                        "instruction": result,
                        "data": event.data,
                    })
            except Exception as e:
                logging.error(f"Trigger handler error for {topic}: {e}")
        return callback

    async def start(self) -> None:
        for topic, handlers in self._handlers.items():
            for handler in handlers:
                cb = self._make_callback(topic, handler)
                self.bus.subscribe(topic, cb)

    async def stop(self) -> None:
        pass


@trace_class
class ReactiveEngine:
    """Manages all reactive triggers and ties them to the EventBus."""
    def __init__(self, bus: EventBus, backend: object, settings: Settings):
        self.bus = bus
        self.settings = settings
        self.backend = backend
        self.file_watcher = FileWatcherTrigger(bus, settings)
        self.event_driven = EventDrivenTrigger(bus, backend, settings)
        self._task: Optional[asyncio.Task] = None

    def watch_file(self, path: str) -> None:
        self.file_watcher.watch(path)

    def on(self, topic: str, handler: ReactiveHandler) -> None:
        self.event_driven.on(topic, handler)

    async def start(self) -> None:
        await self.file_watcher.start()
        await self.event_driven.start()

    async def stop(self) -> None:
        await self.file_watcher.stop()
        await self.event_driven.stop()
