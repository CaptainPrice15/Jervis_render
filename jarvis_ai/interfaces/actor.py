from __future__ import annotations
from jarvis_ai.system_logger import trace_class

import asyncio
from typing import Any, Protocol, runtime_checkable

from jarvis_ai.bus import EventBus

@runtime_checkable
@trace_class
class IActor(Protocol):
    """
    Standard interface for all independent Jervis subsystems (Actors).
    Actors communicate purely via the EventBus.
    """
    
    @property
    def name(self) -> str:
        """The name of the actor."""
        ...
        
    async def start(self, bus: EventBus) -> None:
        """Initialize the actor and subscribe to relevant events."""
        ...
        
    async def stop(self) -> None:
        """Gracefully shut down the actor."""
        ...
