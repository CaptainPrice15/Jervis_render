"""
NLP utilities for improved topic/intent classification and follow-up resolution.
Uses spaCy for dependency parsing and zero-shot classification patterns.
Gracefully degrades when spaCy is not available.
"""
from __future__ import annotations
from jarvis_ai.system_logger import trace_class

import re
from typing import Any, Optional

# Lazy-loaded spaCy model
_nlp = None


def _get_nlp():
    global _nlp
    if _nlp is None:
        try:
            import spacy
            _nlp = spacy.load("en_core_web_sm", disable=["ner", "textcat"])
        except Exception:
            try:
                import spacy
                _nlp = spacy.blank("en")
            except Exception:
                _nlp = False
    return _nlp if _nlp is not False else None


# Extended topic keywords for zero-shot-like classification
TOPIC_SIGNALS: dict[str, list[str]] = {
    "coding": [
        "python", "javascript", "typescript", "code", "function", "class",
        "debug", "bug", "refactor", "api", "endpoint", "async", "await",
        "syntax", "error", "exception", "import", "module", "package",
        "algorithm", "data structure", "variable", "loop", "array",
        "framework", "library", "compiler", "runtime", "deploy",
        "git", "repository", "branch", "commit", "pull request",
    ],
    "research": [
        "research", "investigate", "study", "find", "look up", "search for",
        "tell me about", "what is", "how does", "why is", "explain",
        "define", "meaning of", "history of", "background on",
    ],
    "weather": [
        "weather", "temperature", "forecast", "rain", "sunny", "cloudy",
        "storm", "humidity", "wind", "climate",
    ],
    "email": [
        "email", "mail", "gmail", "outlook", "inbox", "compose",
        "send mail", "check mail", "unread",
    ],
    "media": [
        "youtube", "video", "music", "song", "playlist", "spotify",
        "watch", "listen", "album", "artist",
    ],
    "files": [
        "file", "folder", "directory", "path", "read file", "write file",
        "list files", "delete file", "copy file", "move file",
    ],
    "system": [
        "system", "process", "cpu", "memory", "disk", "volume",
        "mute", "audio", "sound", "notification", "settings",
    ],
    "automation": [
        "automate", "automation", "workflow", "script", "task",
        "schedule", "cron", "reminder",
    ],
    "learning": [
        "learn", "study", "teach", "tutorial", "course", "lesson",
        "how to", "guide", "understand", "skill",
    ],
}

INTENT_SIGNALS: dict[str, list[str]] = {
    "code_write": ["write code", "create code", "generate code", "make code", "build code", "implement"],
    "code_refactor": ["refactor", "improve code", "clean up", "optimize", "reorganize"],
    "code_run": ["run code", "execute code", "run my code", "execute the code"],
    "web_research": ["research", "investigate", "search for", "find information", "look up"],
    "learning_request": ["learn", "teach me", "explain", "what is", "how to", "tutorial"],
    "self_learning": ["self learn", "learn new skill", "teach yourself", "learn from internet"],
    "identity_lookup": ["who am i", "what is my name", "know about me"],
    "system_query": ["system status", "process list", "cpu usage", "memory usage"],
    "system_control_set": ["set volume", "change settings", "adjust", "configure"],
    "system_control_get": ["get settings", "read config", "check status"],
    "automation_create": ["create automation", "build workflow", "make script", "schedule task"],
    "automation_run": ["run automation", "execute workflow", "start task"],
    "open": ["open", "launch", "start"],
    "media_or_search": ["play", "search for", "find"],
}


@trace_class
class NLPClassifier:
    """Smarter topic/intent classifier using spaCy + keyword signals."""

    @staticmethod
    def infer_topic(text: str, previous_topic: str = "") -> str:
        """Smarter topic inference with dependency analysis fallback."""
        lower = text.lower().strip()

        from jarvis_ai.brain import _is_assistant_activity_question, _extract_entities
        if _is_assistant_activity_question(lower):
            return "assistant_status"
        if any(token in lower for token in {"weather", "temperature", "forecast"}):
            return "weather"
        if any(token in lower for token in {"email", "mail", "gmail"}):
            return "email"
        if any(token in lower for token in {"youtube", "music", "song", "spotify", "video"}):
            return "media"
        if any(token in lower for token in {"automate", "automation", "workflow", "task"}):
            return "automation"
        if any(token in lower for token in {"name", "who am i", "remember", "know about me", "identity"}):
            return "identity"
        if any(token in lower for token in {"system status", "guardian status", "threat status"}):
            return "system_status"
        if any(token in lower for token in {"volume", "mute", "audio", "sound"}):
            return "system"

        if len(text.split()) > 8 and _extract_entities(text):
            if any(token in lower for token in {"code", "library", "architecture", "python", "build", "project"}):
                return "coding"
            return "research"

        if any(token in lower for token in {"research", "look up", "find information", "internet", "search web", "search for", "search"}):
            return "research"
        if any(token in lower for token in {"learn", "study", "teach", "tutorial", "how to", "what is", "explain"}):
            return "learning"
        if any(token in lower for token in {"python", "code", "refactor", "debug", "script", "function", "class", "algorithm"}):
            return "coding"
        if any(token in lower for token in {"file", "folder", "directory", "path"}):
            return "files"
        if any(token in lower for token in {"control", "settings", "preferences", "configure", "setup"}):
            return "system_control"

        # Smarter keyword/NLP matching fallback
        nlp = _get_nlp()
        scores: dict[str, float] = {}
        for topic, signals in TOPIC_SIGNALS.items():
            score = 0.0
            for signal in signals:
                if signal in lower:
                    score += 1.0
                # Check for word-boundary matches
                if re.search(rf"\b{re.escape(signal)}\b", lower):
                    score += 0.3
            if score > 0:
                scores[topic] = score

        if nlp and len(text.split()) > 5:
            doc = nlp(text)
            has_question = doc[0].tag_ == "WDT" if doc else False
            if has_question and not scores.get("research"):
                scores["research"] = scores.get("research", 0) + 1.0

        if not scores:
            if previous_topic:
                return previous_topic
            return "general"

        best = max(scores, key=scores.get)
        return best

    @staticmethod
    def infer_intent(text: str, topic: str) -> str:
        """Smarter intent inference using keyword signals + topic context."""
        lower = text.lower().strip()

        from jarvis_ai.brain import _is_assistant_activity_question, _looks_like_self_learning_request
        if _is_assistant_activity_question(lower):
            return "assistant_status"
        if topic == "system_status":
            return "system_query"
        if "refactor" in lower or "refractor" in lower:
            return "code_refactor"
        if _looks_like_self_learning_request(lower):
            return "self_learning"
        if topic == "research":
            return "web_research"
        if topic == "learning":
            return "learning_request"
        if any(token in lower for token in {"who am i", "what is my name", "know about me", "remember about me"}):
            return "identity_lookup"
        if any(token in lower for token in {"open", "launch", "start"}):
            return "open"
        if any(token in lower for token in {"play", "search"}):
            return "media_or_search"
        if topic == "system_control":
            if any(token in lower for token in {"set", "change", "adjust", "modify"}):
                return "system_control_set"
            if any(token in lower for token in {"get", "read", "check", "view"}):
                return "system_control_get"
            return "system_control"
        if topic == "automation":
            if any(token in lower for token in {"create", "build", "make", "generate"}):
                return "automation_create"
            if any(token in lower for token in {"run", "execute", "start"}):
                return "automation_run"
            return "automation"
        if topic == "coding":
            if any(token in lower for token in {"run", "execute"}):
                return "code_run"
            if any(token in lower for token in {"write", "create", "make", "generate", "build", "implement"}):
                return "code_write"
            return "code_write"

        # Smarter keyword/NLP matching fallback
        best_intent = "general"
        best_score = 0.0

        for intent, signals in INTENT_SIGNALS.items():
            score = 0.0
            for signal in signals:
                if signal in lower:
                    score += 2.0
                if re.search(rf"\b{re.escape(signal.split()[-1])}\b", lower):
                    score += 0.5
            if score > best_score:
                best_score = score
                best_intent = intent

        return best_intent


@trace_class
class DependencyResolver:
    """Better follow-up resolution using spaCy dependency parsing."""

    @staticmethod
    def resolve_follow_up(
        user_text: str,
        previous_message: str,
        current_focus: str,
        active_task: str,
    ) -> str:
        """Resolve pronouns and references using dependency parsing."""
        lower = user_text.lower().strip()

        # Direct continuation markers
        if lower in {"continue", "go ahead", "proceed", "do it", "do that", "yes", "yeah", "ok", "okay"}:
            return current_focus or previous_message

        # Use spaCy for pronoun resolution if available
        nlp = _get_nlp()
        if nlp and previous_message and len(user_text.split()) <= 8:
            try:
                doc = nlp(user_text)
                pronouns = [tok for tok in doc if tok.pos_ == "PRON" and tok.text.lower() in {"it", "this", "that", "they", "them"}]

                if pronouns:
                    prev_doc = nlp(previous_message)
                    # Find the most likely antecedent (last noun phrase)
                    nouns = [tok for tok in prev_doc if tok.pos_ in {"NOUN", "PROPN"}]
                    nouns_lower = [tok for tok in prev_doc if tok.pos_ in {"NOUN", "PROPN"}]

                    if nouns:
                        antecedent = nouns[-1].text
                        resolved = user_text
                        for pron in pronouns:
                            resolved = re.sub(rf"\b{re.escape(pron.text)}\b", antecedent, resolved, count=1)
                        return resolved

            except Exception:
                pass

        # Fall back to text-based follow-up resolution
        resolved = DependencyResolver._resolve_text_based(lower, previous_message, current_focus, active_task)
        if resolved == lower:
            return user_text
        return resolved

    @staticmethod
    def _resolve_text_based(
        lower: str, previous_message: str, current_focus: str, active_task: str,
    ) -> str:
        """Text-based follow-up resolution (fallback)."""
        if previous_message and re.search(r"\b(it|that|this|one)\b", lower):
            resolved = previous_message
            # Extract the likely subject from the previous message
            prev_lines = [l for l in previous_message.split("\n") if l.strip() and not l.startswith("[")]
            if prev_lines:
                resolved = prev_lines[-1][:100]
            return lower.replace("it", f"the {resolved}").replace("that", f"the {resolved}")

        if not lower.startswith(("continue", "go ahead", "proceed", "do")):
            return lower

        return lower
