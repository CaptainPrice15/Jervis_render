from __future__ import annotations
from jarvis_ai.system_logger import trace_class

from dataclasses import dataclass
from typing import List

from jarvis_ai.memory import MemoryStore
from jarvis_ai.brain import BrainContext


@dataclass
@trace_class
class Suggestion:
    text: str
    priority: int = 0
    category: str = "general"


_IGNORED_NAMES = {"gourab", "boss", "user"}


@trace_class
class SuggestionEngine:
    def __init__(self, memory: MemoryStore):
        self.memory = memory

    def generate_suggestions(self, brain_context: BrainContext) -> List[str]:
        suggestions: List[Suggestion] = []
        owner_name = self.memory.get_profile_value("name", "").lower().strip()

        recent_facts = self.memory.recent_facts(limit=5)
        learned_abilities = self.memory.learned_abilities_summary(limit=3)
        current_focus = self.memory.current_focus()
        active_task = self.memory.active_task()
        intent = brain_context.intent
        topic = brain_context.topic
        ls = brain_context.life_state or {}

        def _meaningful(name: str) -> bool:
            n = name.strip().lower()
            if not n or n in _IGNORED_NAMES:
                return False
            if owner_name and n == owner_name:
                return False
            return True

        if active_task and _meaningful(active_task):
            suggestions.append(
                Suggestion(f"Continue working on: {active_task}", priority=3, category="maintenance")
            )

        # Health recommendations from life context
        if ls.get("break_needed"):
            suggestions.append(
                Suggestion("You have been working for a while. Consider a short break.", priority=4, category="wellness")
            )

        if ls.get("stress_signals", 0) > 0:
            suggestions.append(
                Suggestion("I notice increased system stress. Need me to simplify things?", priority=3, category="wellness")
            )

        focus_min = ls.get("focus_duration_minutes", 0)
        if focus_min > 60 and topic not in {"assistant_status", "identity"}:
            suggestions.append(
                Suggestion(f"You have been focused for {focus_min} minutes. Rest your eyes for a moment?", priority=3, category="wellness")
            )

        # Learning suggestions
        if brain_context.autonomous_learning_topic:
            suggestions.append(
                Suggestion(f"I'm learning about '{brain_context.autonomous_learning_topic}' in the background. Want a summary soon?", priority=3, category="learning")
            )

        if learned_abilities and intent not in {"self_learning", "web_research", "identity"}:
            ab = learned_abilities[0]
            if _meaningful(ab) and not any(n in ab.lower() for n in _IGNORED_NAMES):
                suggestions.append(
                    Suggestion(f"Practice learned ability: {ab}", priority=2, category="learning")
                )

        if topic == "coding":
            if intent == "code_write":
                suggestions.extend([
                    Suggestion("Consider testing the code you just wrote.", priority=2, category="coding"),
                    Suggestion("Would you like me to help debug or improve this code?", priority=1, category="coding"),
                ])
            elif intent == "code_refactor":
                suggestions.append(
                    Suggestion("Run tests to ensure refactoring didn't break functionality.", priority=2, category="coding")
                )
            elif intent == "code_run":
                suggestions.append(
                    Suggestion("Check the output for correctness.", priority=1, category="coding")
                )

        if topic == "research" or intent == "web_research":
            suggestions.append(
                Suggestion("Would you like me to help apply this research to a practical example?", priority=2, category="learning")
            )

        if not current_focus and not active_task and topic not in {"assistant_status", "identity"}:
            suggestions.append(
                Suggestion("What would you like to work on or learn about today?", priority=2, category="general")
            )

        if not learned_abilities and topic in {"coding", "learning"}:
            suggestions.append(
                Suggestion("Want to learn a new ability from the internet?", priority=1, category="learning")
            )

        suggestions.sort(key=lambda s: s.priority, reverse=True)

        seen = set()
        filtered = []
        for s in suggestions:
            if s.text not in seen:
                seen.add(s.text)
                filtered.append(s.text)

        return filtered[:3]
