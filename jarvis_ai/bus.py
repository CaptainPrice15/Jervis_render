from __future__ import annotations
from jarvis_ai.system_logger import trace_class

import asyncio
import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Callable, Dict, List, Optional, Set

@dataclass(slots=True)
@trace_class
class Event:
    topic: str
    source: str
    data: Dict[str, Any] = field(default_factory=dict)
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())

@trace_class
class EventBus:
    """Internal message bus for micro-agent orchestration."""
    def __init__(self) -> None:
        self.subscribers: Dict[str, Set[Callable]] = {}
        self.queue: asyncio.Queue[Event] = asyncio.Queue()
        self.running = False
        self._loop_task: Optional[asyncio.Task] = None

    def subscribe(self, topic: str, callback: Callable[[Event], Any]) -> None:
        if topic not in self.subscribers:
            self.subscribers[topic] = set()
        self.subscribers[topic].add(callback)

    def unsubscribe(self, topic: str, callback: Callable[[Event], Any]) -> None:
        if topic in self.subscribers:
            self.subscribers[topic].discard(callback)

    async def emit(self, topic: str, source: str, data: Dict[str, Any] = None) -> None:
        event = Event(topic=topic, source=source, data=data or {})
        await self.queue.put(event)

    async def start(self) -> None:
        if self.running:
            return
        self.running = True
        self._loop_task = asyncio.create_task(self._event_loop())

    async def stop(self) -> None:
        self.running = False
        if self._loop_task:
            self._loop_task.cancel()
            try:
                await self._loop_task
            except asyncio.CancelledError:
                pass

    async def _event_loop(self) -> None:
        while self.running:
            try:
                event = await self.queue.get()
                
                # Notify subscribers for this specific topic
                if event.topic in self.subscribers:
                    for callback in self.subscribers[event.topic]:
                        try:
                            if asyncio.iscoroutinefunction(callback):
                                asyncio.create_task(callback(event))
                            else:
                                callback(event)
                        except Exception as e:
                            logging.error(f"Error in event subscriber {callback}: {e}")
                
                # Notify wildcard subscribers
                if "*" in self.subscribers:
                    for callback in self.subscribers["*"]:
                        try:
                            if asyncio.iscoroutinefunction(callback):
                                asyncio.create_task(callback(event))
                            else:
                                callback(event)
                        except Exception as e:
                            logging.error(f"Error in wildcard subscriber: {e}")
                            
                self.queue.task_done()
            except asyncio.CancelledError:
                break
            except Exception as e:
                logging.error(f"Error in event bus loop: {e}")

# Global bus instance for convenience
_bus = None

def get_bus() -> EventBus:
    global _bus
    if _bus is None:
        _bus = EventBus()
    return _bus
