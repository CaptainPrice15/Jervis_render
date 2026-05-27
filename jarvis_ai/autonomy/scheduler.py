from jarvis_ai.system_logger import trace_class
import asyncio
import time
import datetime
from jarvis_ai.config import Settings
from jarvis_ai.interfaces.memory import IMemoryStore

try:
    import schedule
    SCHEDULE_AVAILABLE = True
except ImportError:
    SCHEDULE_AVAILABLE = False

@trace_class
class AutonomyScheduler:
    """Handles time-based background autonomous events."""
    def __init__(self, settings: Settings, memory: IMemoryStore, backend: object):
        self.settings = settings
        self.memory = memory
        self.backend = backend
        self.running = False
        self._loop = None

        if SCHEDULE_AVAILABLE:
            self._setup_jobs()

    def _setup_jobs(self):
        # Example: Daily end-of-day consolidation
        schedule.every().day.at("23:00").do(self.memory.consolidate_memories)
        
        # Example: Proactive Idle maintenance every hour
        if self.settings.enable_idle_maintenance:
            schedule.every(1).hours.do(self._trigger_maintenance)

    def _trigger_maintenance(self):
        """Spawns an async task to run the maintenance routine."""
        from .maintenance import MaintenanceTask
        if self._loop is None:
            return
        task = MaintenanceTask(self.settings, self.memory, self.backend)
        asyncio.run_coroutine_threadsafe(task.run(), self._loop)

    async def start_loop(self):
        if not SCHEDULE_AVAILABLE:
            return
            
        self.running = True
        self._loop = asyncio.get_running_loop()
        while self.running:
            # Run pending scheduled tasks in a thread to not block asyncio
            await asyncio.to_thread(schedule.run_pending)
            await asyncio.sleep(60) # check every minute

    async def stop(self):
        self.running = False
        if SCHEDULE_AVAILABLE:
            schedule.clear()
