from jarvis_ai.system_logger import trace_class
import asyncio
import logging
from typing import List

from jarvis_ai.bus import EventBus
from jarvis_ai.interfaces.actor import IActor

@trace_class
class JarvisEngine:
    """
    The headless core engine for Jervis.
    Responsible for initializing the EventBus, registering plugins (Actors),
    and managing their lifecycle.
    """
    def __init__(self):
        self.bus = EventBus()
        self.actors: List[IActor] = []
        self._running = False
        self._shutdown_event = asyncio.Event()
        
    def register_actor(self, actor: IActor) -> None:
        self.actors.append(actor)
        logging.info(f"Registered actor: {actor.name}")
        
    async def start(self) -> None:
        """Boot the bus and start all registered actors."""
        if self._running:
            return
        self._running = True
        
        # Start the event bus
        await self.bus.start()
        
        # Start all actors
        for actor in self.actors:
            try:
                await actor.start(self.bus)
            except Exception as e:
                logging.error(f"Failed to start actor {actor.name}: {e}")

        # Signal startup to all actors
        await self.bus.emit("system.startup", "engine", {})
                
        # Keep engine running until shutdown event is set
        await self._shutdown_event.wait()
            
    async def stop(self) -> None:
        """Gracefully shut down all actors and the event bus."""
        self._running = False
        self._shutdown_event.set()
        
        # Stop actors in reverse order of registration
        for actor in reversed(self.actors):
            try:
                await actor.stop()
                logging.info(f"Stopped actor: {actor.name}")
            except Exception as e:
                logging.error(f"Failed to stop actor {actor.name}: {e}")
                
        # Stop the event bus
        await self.bus.stop()
        logging.info("JarvisEngine stopped.")
