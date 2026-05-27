from __future__ import annotations
from jarvis_ai.system_logger import trace_class

import threading
import logging
from typing import Any, Dict

logger = logging.getLogger(__name__)

@trace_class
class SwarmBlackboard:
    """
    Thread-safe global Swarm Blackboard for parallel sub-agents.
    Acts as a shared memory blackboard to cache side-effect-free, expensive
    results such as duckduckgo queries, RAG results, or web fetches.
    """
    _instance = None
    _lock = threading.Lock()

    def __new__(cls, *args, **kwargs):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super(SwarmBlackboard, cls).__new__(cls)
                cls._instance.data = {}
                cls._instance.lock = threading.RLock()
            return cls._instance

    def get(self, key: str) -> Any | None:
        with self.lock:
            val = self.data.get(key)
            if val is not None:
                logger.info(f"SwarmBlackboard: Cache hit for key: {key[:80]}")
            return val

    def set(self, key: str, value: Any) -> None:
        with self.lock:
            logger.info(f"SwarmBlackboard: Caching result for key: {key[:80]}")
            self.data[key] = value

    def clear(self) -> None:
        with self.lock:
            self.data.clear()
            logger.info("SwarmBlackboard: Cleared all caches.")

def get_blackboard() -> SwarmBlackboard:
    return SwarmBlackboard()
