from jarvis_ai.system_logger import trace_class
from abc import ABC, abstractmethod
from typing import Any

@trace_class
class JarvisAction(ABC):
    """Command Pattern base class for significant Jervis actions."""

    def __init__(self, priority: int = 0):
        self.priority = priority

    @abstractmethod
    async def execute(self) -> str:
        """Execute the action. Returns a status message."""
        pass

    @abstractmethod
    async def revert(self) -> str:
        """Undo the action. Returns a status message."""
        pass

    @abstractmethod
    def describe(self) -> str:
        """Return a human-readable description of what this action does."""
        pass

    def requires_approval(self) -> bool:
        """Return True if this action requires user pre-approval.
        High-priority actions (priority >= 8) require approval by default.
        """
        return self.priority >= 8
