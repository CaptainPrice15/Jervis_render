from __future__ import annotations
from jarvis_ai.system_logger import trace_class

import asyncio
import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Callable

from jarvis_ai.bus import EventBus


@dataclass
@trace_class
class ScheduledTask:
    name: str
    interval_seconds: int
    callback: Callable
    last_run: datetime | None = None
    enabled: bool = True
    one_shot: bool = False


@trace_class
class BackgroundTaskManager:
    def __init__(self, bus: EventBus | None = None):
        self.bus = bus
        self.tasks: list[ScheduledTask] = []
        self._running = False
        self._loop_task: asyncio.Task | None = None

    def add_task(self, name: str, interval_seconds: int, callback: Callable, one_shot: bool = False):
        self.tasks.append(
            ScheduledTask(
                name=name,
                interval_seconds=interval_seconds,
                callback=callback,
                one_shot=one_shot,
            )
        )
        logging.info(f"BackgroundTask: scheduled '{name}' every {interval_seconds}s")

    def remove_task(self, name: str) -> bool:
        before = len(self.tasks)
        self.tasks = [t for t in self.tasks if t.name != name]
        return len(self.tasks) < before

    async def start(self):
        if self._running:
            return
        self._running = True
        self._loop_task = asyncio.create_task(self._run_loop())
        logging.info("BackgroundTaskManager started.")

    async def stop(self):
        self._running = False
        if self._loop_task:
            self._loop_task.cancel()
            try:
                await self._loop_task
            except asyncio.CancelledError:
                pass
        logging.info("BackgroundTaskManager stopped.")

    async def _run_loop(self):
        while self._running:
            now = datetime.now()
            for task in self.tasks:
                if not task.enabled:
                    continue
                if task.last_run is None:
                    should_run = True
                else:
                    elapsed = (now - task.last_run).total_seconds()
                    should_run = elapsed >= task.interval_seconds

                if should_run:
                    try:
                        if asyncio.iscoroutinefunction(task.callback):
                            await task.callback()
                        else:
                            await asyncio.to_thread(task.callback)
                        task.last_run = now
                    except Exception as e:
                        logging.error(f"Background task '{task.name}' failed: {e}")

                    if task.one_shot:
                        task.enabled = False

            await asyncio.sleep(5)
