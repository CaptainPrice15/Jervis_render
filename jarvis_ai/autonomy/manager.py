from jarvis_ai.system_logger import trace_class
import asyncio
import logging
from jarvis_ai.bus import EventBus
from jarvis_ai.config import Settings
from jarvis_ai.interfaces.memory import IMemoryStore
from jarvis_ai.interfaces.tools import IToolRegistry

from .executor import DAGExecutor
from .swarm import SwarmOrchestrator

@trace_class
class AutonomyManager:
    """Orchestrates all background autonomous tasks for Jervis."""
    def __init__(self, settings: Settings, memory: IMemoryStore, tools: IToolRegistry, backend: object, bus: EventBus = None, agent_manager: object = None):
        self.settings = settings
        self.memory = memory
        self.tools = tools
        self.backend = backend
        self.bus = bus
        self.agent_manager = agent_manager
        self.running = False
        self.tasks: list[asyncio.Task] = []

        # Modules to be initialized later
        self.ambient_monitor = None
        self.scheduler = None
        self.resource_optimizer = None
        self.reactive_engine = None

        # On-demand modules
        self.executor = DAGExecutor(settings, memory, tools, backend, bus=bus)
        self.swarm = SwarmOrchestrator(settings, memory, tools, backend, bus=bus, agent_manager=agent_manager)

    async def start(self):
        """Start the autonomy loops if enabled in settings."""
        if not self.settings.enable_autonomy or self.running:
            return

        self.running = True
        
        # 1. Start Ambient Context Monitor
        if self.settings.enable_ambient_context:
            from .ambient import AmbientMonitor
            self.ambient_monitor = AmbientMonitor(self.settings, self.memory)
            self.tasks.append(asyncio.create_task(self.ambient_monitor.start_monitoring()))
            
        # 2. Start Scheduled Tasks
        if self.settings.enable_scheduled_tasks:
            from .scheduler import AutonomyScheduler
            self.scheduler = AutonomyScheduler(self.settings, self.memory, self.backend)
            self.tasks.append(asyncio.create_task(self.scheduler.start_loop()))

        # 3. Start Resource Optimizer (Optimization for Memory Limit)
        from .maintenance import ResourceOptimizer
        self.resource_optimizer = ResourceOptimizer(self.settings, self.memory)
        self.tasks.append(asyncio.create_task(self.resource_optimizer.start_loop()))

        # 4. Start Reactive Engine (triggers, file watchers)
        if self.bus:
            from .triggers import ReactiveEngine
            self.reactive_engine = ReactiveEngine(self.bus, self.backend, self.settings)
            self.tasks.append(asyncio.create_task(self.reactive_engine.start()))

        self.memory.add_fact("Autonomy Engine started", source="autonomy")

    async def stop(self):
        """Stop all autonomy loops."""
        self.running = False
        
        if self.ambient_monitor:
            await self.ambient_monitor.stop()
        if self.scheduler:
            await self.scheduler.stop()
        if self.resource_optimizer:
            await self.resource_optimizer.stop()
        if self.reactive_engine:
            await self.reactive_engine.stop()

        for task in self.tasks:
            task.cancel()
        
        if self.tasks:
            await asyncio.gather(*self.tasks, return_exceptions=True)
            
        self.tasks.clear()
        self.memory.add_fact("Autonomy Engine stopped", source="autonomy")
