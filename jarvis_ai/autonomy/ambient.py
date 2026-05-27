from jarvis_ai.system_logger import trace_class
import asyncio
import os
from jarvis_ai.config import Settings
from jarvis_ai.interfaces.memory import IMemoryStore

try:
    import pygetwindow as gw
    PYGETWINDOW_AVAILABLE = True
except ImportError:
    PYGETWINDOW_AVAILABLE = False

@trace_class
class AmbientMonitor:
    """Monitors OS environment (like active windows) to maintain ambient context."""
    def __init__(self, settings: Settings, memory: IMemoryStore):
        self.settings = settings
        self.memory = memory
        self.running = False
        self.last_title = ""

    async def start_monitoring(self):
        if not PYGETWINDOW_AVAILABLE or os.name != 'nt':
            return # Currently only reliable on Windows via pygetwindow
            
        self.running = True
        while self.running:
            try:
                # Get the currently active window
                active_window = gw.getActiveWindow()
                if active_window and active_window.title:
                    title = active_window.title.strip()
                    if title and title != self.last_title:
                        # Extract clean app name or context
                        # E.g., "main.py - Jervis - Visual Studio Code" -> Focus: "main.py"
                        clean_focus = self._extract_focus_from_title(title)
                        if clean_focus:
                            self.memory.set_context_value("current_focus", clean_focus)
                            # We don't log a fact for every window change to prevent bloat,
                            # just update the transient context so the brain knows what you are looking at.
                        self.last_title = title
            except Exception:
                pass
                
            await asyncio.sleep(self.settings.ambient_monitor_interval) # Poll using configured interval
            
    async def stop(self):
        self.running = False

    def _extract_focus_from_title(self, title: str) -> str:
        """Heuristic to extract the relevant topic from a window title."""
        title_lower = title.lower()
        
        if "visual studio code" in title_lower or "vscode" in title_lower:
            # Format usually "filename - project - Visual Studio Code"
            parts = title.split(" - ")
            return parts[0] if parts else title
            
        if "google chrome" in title_lower or "brave" in title_lower or "edge" in title_lower:
            parts = title.split(" - ")
            # Ignore new tabs
            if "new tab" in title_lower:
                return ""
            return parts[0] if parts else title
            
        if "cmd" in title_lower or "powershell" in title_lower or "terminal" in title_lower:
            return "terminal"
            
        return title
