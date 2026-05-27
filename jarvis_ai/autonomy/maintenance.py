from __future__ import annotations
from jarvis_ai.system_logger import trace_class

import asyncio
import subprocess
import gc
import os
try:
    import psutil
except ImportError:
    psutil = None
from pathlib import Path
from jarvis_ai.config import Settings
from jarvis_ai.interfaces.memory import IMemoryStore

@trace_class
class MaintenanceTask:
    """Proactive idle codebase scanning and testing."""
    def __init__(self, settings: Settings, memory: IMemoryStore, backend: object):
        self.settings = settings
        self.memory = memory
        self.backend = backend
        self.workspace = Path(settings.workspace_root)

    async def run(self):
        """Execute maintenance sequence."""
        # 1. Search for tests
        if not self.workspace.exists():
            return

        test_files = list(self.workspace.rglob("test_*.py"))
        if not test_files:
            return

        # 2. Run tests silently
        try:
            # Check if pytest is available
            result = await asyncio.to_thread(
                subprocess.run,
                ["pytest", str(self.workspace), "-q", "--disable-warnings"],
                capture_output=True,
                text=True,
                creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, 'CREATE_NO_WINDOW') else 0
            )

            if result.returncode != 0:
                # Tests failed! Trigger Swarm / Self-Healing
                self.memory.add_fact("Autonomous maintenance detected failing tests.", source="autonomy")
                await self._heal_tests(result.stdout)
                
        except FileNotFoundError:
            # Pytest not installed
            pass

    async def _heal_tests(self, test_output: str):
        """Pass test output to the LLM backend to figure out a fix."""
        if not self.backend:
            return
            
        prompt = (
            f"The background maintenance task found failing tests.\n\nOutput:\n{test_output[-1000:]}\n\n"
            f"Identify the root cause. You are running in an autonomous background loop."
        )
        
        messages = [
            {"role": "system", "content": "You are Jervis's autonomous codebase maintenance sub-agent. Analyze failing tests and propose a fix."},
            {"role": "user", "content": prompt}
        ]
        
        try:
            chunks = []
            async for chunk in self.backend.respond(
                system_prompt="You are Jervis's autonomous codebase maintenance sub-agent. Analyze failing tests and propose a fix.",
                messages=messages,
                tools=[], # Keep it read-only for safety right now
                tool_executor=None,
                memory=self.memory,
                brain_context=None
            ):
                chunks.append(chunk)
                
            analysis = "".join(chunks).strip()
            self.memory.add_fact(f"Test analysis complete: {analysis[:100]}...", source="autonomy")
            
            # Log as an active task for the user to review
            self.memory.upsert_task("Review failing tests identified by autonomous maintenance", status="active", source="autonomy")
            
        except Exception:
            pass

@trace_class
class ResourceOptimizer:
    """Monitors and optimizes system resource usage for Jervis."""
    def __init__(self, settings: Settings, memory: IMemoryStore):
        self.settings = settings
        self.memory = memory
        self.process = psutil.Process(os.getpid()) if psutil else None
        self.memory_limit_mb = settings.memory_limit_mb
        self.running = False

    async def start_loop(self, interval: int = 60):
        """Periodically check and optimize resources."""
        if not self.process:
            return
            
        self.running = True
        while self.running:
            try:
                # Get memory usage in MB
                rss_mb = self.process.memory_info().rss / (1024 * 1024)
                
                if rss_mb > self.memory_limit_mb:
                    self.memory.add_fact(
                        f"Resource Optimizer: Memory usage ({rss_mb:.1f}MB) exceeds limit ({self.memory_limit_mb}MB). Initiating optimization.",
                        source="system"
                    )
                    await self.optimize()
                
                await asyncio.sleep(interval)
            except asyncio.CancelledError:
                break
            except Exception as e:
                await asyncio.sleep(interval)

    async def optimize(self):
        """Perform memory optimization steps."""
        # 1. Force Garbage Collection
        gc.collect()
        
        # 2. Consolidate Memory Store (prunes graph and facts)
        self.memory.consolidate_memories()
        
        # 3. Final GC
        gc.collect()
        
        new_rss_mb = self.process.memory_info().rss / (1024 * 1024)
        self.memory.add_fact(
            f"Resource Optimizer: Optimization complete. New memory usage: {new_rss_mb:.1f}MB.",
            source="system"
        )

    async def stop(self):
        self.running = False
