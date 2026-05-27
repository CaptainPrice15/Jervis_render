from __future__ import annotations
from jarvis_ai.system_logger import trace_class

import abc
from typing import Any, List, Optional, Set, Dict
from pathlib import Path
from dataclasses import dataclass


@trace_class
class IMemoryStore(abc.ABC):
    @abc.abstractmethod
    def load(self) -> None:
        ...

    @abc.abstractmethod
    def save_async(self) -> None:
        ...

    @abc.abstractmethod
    def add_fact(self, text: str, source: str = "conversation", tags: List[str] | None = None) -> None:
        ...

    @abc.abstractmethod
    def relevant_memories(self, text: str, limit: int = 5) -> List[str]:
        ...

    @abc.abstractmethod
    def prune_memory(self, decay_threshold_days: int = 30, min_weight: float = 0.1) -> int:
        ...

    # Existing API Methods (Maintained for Compatibility)
    @abc.abstractmethod
    def recent_facts(self, limit: int = 8) -> List[str]:
        ...

    @abc.abstractmethod
    def profile_summary(self) -> List[str]:
        ...

    @abc.abstractmethod
    def preferences_summary(self) -> List[str]:
        ...

    @abc.abstractmethod
    def set_profile_value(self, key: str, value: str) -> None:
        ...

    @abc.abstractmethod
    def set_preference(self, key: str, value: str) -> None:
        ...

    @abc.abstractmethod
    def set_context_value(self, key: str, value: Any) -> None:
        ...

    @abc.abstractmethod
    def current_focus(self) -> str:
        ...

    @abc.abstractmethod
    def active_task(self) -> str:
        ...

    @abc.abstractmethod
    def context_snapshot(self, limit: int = 10) -> List[str]:
        ...

    @abc.abstractmethod
    def recent_history(self, limit: int = 10) -> List[Dict[str, str]]:
        ...

    @abc.abstractmethod
    def task_summary(self, limit: int = 5) -> List[str]:
        ...

    @abc.abstractmethod
    def upsert_task(self, title: str, status: str = "open", source: str = "direct") -> None:
        ...

    @abc.abstractmethod
    def add_learned_ability(self, description: str, source: str = "internet", topic: str = "", summary: str = "", sources: List = None, practice_prompt: str = "") -> bool:
        ...

    @abc.abstractmethod
    def store_skill_validation(self, description: str, validation_result: str) -> bool:
        ...

    @abc.abstractmethod
    def latest_learned_ability(self) -> Optional[Dict[str, Any]]:
        ...

    @abc.abstractmethod
    def learned_abilities_summary(self, limit: int = 5) -> List[str]:
        ...

    @abc.abstractmethod
    def log_learning_attempt(self, topic: str, success: bool, error: str = "") -> None:
        ...

    @abc.abstractmethod
    def should_attempt_learning(self, topic: str, cooldown_hours: int = 1) -> bool:
        ...

    @abc.abstractmethod
    def remember_user_text(self, text: str) -> List[str]:
        ...

    @abc.abstractmethod
    def log_exchange(self, user_text: str, assistant_text: str) -> None:
        ...

    @abc.abstractmethod
    def consolidate_memories(self) -> None:
        ...