from __future__ import annotations
from jarvis_ai.system_logger import trace_class

import logging
import re
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional, Set

from jarvis_ai.config import Settings
from jarvis_ai.interfaces.memory import IMemoryStore

logger = logging.getLogger(__name__)


@trace_class
class BanterStyle(Enum):
    FORMAL = "formal"
    FRIENDLY = "friendly"
    WITTY = "witty"
    SARCASTIC = "sarcastic"


@trace_class
class TrustTier(Enum):
    BASIC = 1       # Default: information & tools
    ELEVATED = 2    # Can spend money, make decisions
    TRUSTED = 3     # Can message people, automate sensitive tasks


@trace_class
class UserEmotion(Enum):
    NEUTRAL = "neutral"
    HAPPY = "happy"
    FRUSTRATED = "frustrated"
    CURIOUS = "curious"
    ANXIOUS = "anxious"
    ANGRY = "angry"
    SAD = "sad"
    TIRED = "tired"
    GRATEFUL = "grateful"
    SARCASTIC = "sarcastic"
    URGENT = "urgent"

# Positive / negative keywords for rule-based sentiment
_POSITIVE_WORDS: Set[str] = {
    "thanks", "thank", "great", "awesome", "amazing", "perfect", "love",
    "wonderful", "excellent", "good", "nice", "helpful", "brilliant",
    "fantastic", "superb", "impressive", "appreciate", "grateful",
    "you're the best", "well done", "good job", "perfect",
}
_NEGATIVE_WORDS: Set[str] = {
    "bad", "terrible", "awful", "horrible", "hate", "useless", "stupid",
    "worst", "wrong", "broken", "fail", "failed", "sucks", "crap",
    "annoying", "frustrating", "angry", "mad", "slow", "pathetic",
    "disappointed", "useless",
}
_FRUSTRATION_PATTERNS: List[re.Pattern] = [
    re.compile(r"\bwhy (doesn't|won't|isn't|can't)\b", re.IGNORECASE),
    re.compile(r"\b(stop|enough|quit)\b", re.IGNORECASE),
    re.compile(r"[A-Z]{4,}"),  # SHOUTING
    re.compile(r"!{3,}"),      # Multiple exclamation marks
]
_CURIOSITY_PATTERNS: List[re.Pattern] = [
    re.compile(r"\b(what if|how does|why is|i wonder|tell me about)\b", re.IGNORECASE),
    re.compile(r"\?$"),  # Ends with question mark
]
_SARCASM_MARKERS: List[str] = [
    "oh really", "sure you did", "of course", "obviously", "as if",
    "yeah right", "how convenient",
]
_GRATITUDE_PATTERNS: List[re.Pattern] = [
    re.compile(r"\b(thanks|thank you|appreciate|grateful)\b", re.IGNORECASE),
    re.compile(r"\b(you('re| are) (the )?(best|great|amazing))\b", re.IGNORECASE),
]


@dataclass(slots=True)
@trace_class
class RelationshipState:
    affinity_score: float = 0.0         # -5.0 to 5.0
    banter_style: str = BanterStyle.FORMAL.value
    trust_tier: int = TrustTier.BASIC.value
    total_interactions: int = 0
    positive_interactions: int = 0
    negative_interactions: int = 0
    current_user_emotion: str = UserEmotion.NEUTRAL.value
    dominant_user_emotion: str = UserEmotion.NEUTRAL.value
    last_interaction: str = ""
    last_interaction_time: str = ""
    consecutive_positive: int = 0
    consecutive_negative: int = 0
    nickname: str = ""                  # user's preferred address

    def to_dict(self) -> Dict[str, Any]:
        return {
            "affinity_score": round(self.affinity_score, 2),
            "banter_style": self.banter_style,
            "trust_tier": self.trust_tier,
            "total_interactions": self.total_interactions,
            "positive_interactions": self.positive_interactions,
            "negative_interactions": self.negative_interactions,
            "current_user_emotion": self.current_user_emotion,
            "dominant_user_emotion": self.dominant_user_emotion,
            "consecutive_positive": self.consecutive_positive,
            "consecutive_negative": self.consecutive_negative,
            "nickname": self.nickname,
        }

    def summarize(self) -> str:
        return (
            f"Affinity: {round(self.affinity_score, 1)}/5.0 | "
            f"Style: {self.banter_style} | "
            f"Trust: L{self.trust_tier} | "
            f"Mood: {self.current_user_emotion}"
        )


@trace_class
class RelationshipMemory:
    """
    P5.3 Emotional Graph — tracks relationship dynamics, emotion history,
    and evolves banter style and trust over time.
    """

    def __init__(self, settings: Settings, memory: IMemoryStore, bus=None):
        self.settings = settings
        self.memory = memory
        self.bus = bus
        self.state = RelationshipState()
        self._emotion_history: List[Dict[str, Any]] = []
        self._last_classification: str = ""

    async def start(self):
        self._load_state()
        logger.info(
            f"RelationshipMemory loaded: affinity={self.state.affinity_score}, "
            f"style={self.state.banter_style}, trust=L{self.state.trust_tier}"
        )

    async def stop(self):
        self._save_state()
        logger.info("RelationshipMemory saved.")

    def classify_emotion(self, text: str) -> UserEmotion:
        """Classify user emotion from text using rule-based heuristics."""
        lowered = text.lower().strip()

        if not lowered:
            return UserEmotion.NEUTRAL

        # Check gratitude first (can overlap with positive)
        if any(p.search(lowered) for p in _GRATITUDE_PATTERNS):
            return UserEmotion.GRATEFUL

        # Check frustration signals (shouting, multiple !!, patterns)
        if any(p.search(text) for p in _FRUSTRATION_PATTERNS):
            return UserEmotion.FRUSTRATED

        # Check anger
        word_count = len(lowered.split())
        neg_hits = sum(1 for w in _NEGATIVE_WORDS if w in lowered)
        if word_count > 0 and neg_hits / max(word_count, 1) > 0.15:
            return UserEmotion.ANGRY

        # Sarcasm markers
        if any(m in lowered for m in _SARCASM_MARKERS):
            return UserEmotion.SARCASTIC

        # Curiosity
        if any(p.search(lowered) for p in _CURIOSITY_PATTERNS):
            return UserEmotion.CURIOUS

        # Positive / happy
        pos_hits = sum(1 for w in _POSITIVE_WORDS if w in lowered)
        neg_hits = sum(1 for w in _NEGATIVE_WORDS if w in lowered)
        if pos_hits > neg_hits:
            return UserEmotion.HAPPY

        # Short / tired / brief responses
        if word_count <= 2:
            return UserEmotion.TIRED

        return UserEmotion.NEUTRAL

    def record_interaction(self, user_text: str, assistant_text: str):
        """Record an interaction and update relationship metrics."""
        emotion = self.classify_emotion(user_text)
        now = datetime.now().isoformat(timespec="seconds")

        entry = {
            "emotion": emotion.value,
            "text_snippet": user_text[:80],
            "timestamp": now,
        }
        self._emotion_history.append(entry)
        if len(self._emotion_history) > 500:
            self._emotion_history = self._emotion_history[-500:]

        self.state.total_interactions += 1
        self.state.last_interaction = user_text[:120]
        self.state.last_interaction_time = now
        self.state.current_user_emotion = emotion.value

        # Update affinity
        delta = self._affinity_delta(emotion)
        self.state.affinity_score = max(-5.0, min(5.0, self.state.affinity_score + delta))
        self.state.consecutive_positive = (self.state.consecutive_positive + 1) if delta > 0 else 0
        self.state.consecutive_negative = (self.state.consecutive_negative + 1) if delta < 0 else 0

        if delta > 0:
            self.state.positive_interactions += 1
        elif delta < 0:
            self.state.negative_interactions += 1

        # Update dominant emotion (most frequent in recent history)
        self._update_dominant_emotion()

        # Evolve banter style based on affinity
        self._evolve_banter_style()

        # Check trust tier
        self._check_trust_tier()

        # Tag the memory fact with emotion if it was memorable interaction
        if emotion in (UserEmotion.GRATEFUL, UserEmotion.HAPPY, UserEmotion.FRUSTRATED):
            tag = f"emotion:{emotion.value}"
            self.memory.add_fact(
                f"Interaction: user felt {emotion.value} — \"{user_text[:100]}\"",
                source="relationship",
                tags=[tag],
            )

    def _affinity_delta(self, emotion: UserEmotion) -> float:
        mapping = {
            UserEmotion.GRATEFUL: 0.3,
            UserEmotion.HAPPY: 0.2,
            UserEmotion.CURIOUS: 0.1,
            UserEmotion.NEUTRAL: 0.0,
            UserEmotion.TIRED: -0.05,
            UserEmotion.SARCASTIC: -0.1,
            UserEmotion.ANXIOUS: -0.1,
            UserEmotion.FRUSTRATED: -0.2,
            UserEmotion.ANGRY: -0.3,
            UserEmotion.SAD: -0.15,
            UserEmotion.URGENT: 0.0,
        }
        return mapping.get(emotion, 0.0)

    def _update_dominant_emotion(self):
        recent = self._emotion_history[-50:]
        if not recent:
            return
        counts: Dict[str, int] = {}
        for e in recent:
            em = e["emotion"]
            counts[em] = counts.get(em, 0) + 1
        dominant = max(counts, key=counts.get)
        self.state.dominant_user_emotion = dominant

    def _evolve_banter_style(self):
        affinity = self.state.affinity_score
        if affinity >= 3.0:
            self.state.banter_style = BanterStyle.SARCASTIC.value
        elif affinity >= 1.5:
            self.state.banter_style = BanterStyle.WITTY.value
        elif affinity >= 0.3:
            self.state.banter_style = BanterStyle.FRIENDLY.value
        else:
            self.state.banter_style = BanterStyle.FORMAL.value

    def _check_trust_tier(self):
        affinity = self.state.affinity_score
        total = self.state.total_interactions
        if affinity >= 3.0 and total >= 100:
            self.state.trust_tier = TrustTier.TRUSTED.value
        elif affinity >= 1.5 and total >= 30:
            self.state.trust_tier = TrustTier.ELEVATED.value
        else:
            self.state.trust_tier = TrustTier.BASIC.value

    def get_emotion_history(self, limit: int = 20) -> List[Dict[str, Any]]:
        return self._emotion_history[-limit:]

    def get_state(self) -> RelationshipState:
        return self.state

    def set_nickname(self, nickname: str):
        self.state.nickname = nickname.strip()
        self._save_state()

    def _load_state(self):
        saved = self.memory.context.get("relationship_state")
        if saved and isinstance(saved, dict):
            self.state.affinity_score = saved.get("affinity_score", 0.0)
            self.state.banter_style = saved.get("banter_style", BanterStyle.FORMAL.value)
            self.state.trust_tier = saved.get("trust_tier", TrustTier.BASIC.value)
            self.state.total_interactions = saved.get("total_interactions", 0)
            self.state.positive_interactions = saved.get("positive_interactions", 0)
            self.state.negative_interactions = saved.get("negative_interactions", 0)
            self.state.dominant_user_emotion = saved.get("dominant_user_emotion", UserEmotion.NEUTRAL.value)
            self.state.consecutive_positive = saved.get("consecutive_positive", 0)
            self.state.consecutive_negative = saved.get("consecutive_negative", 0)
            self.state.nickname = saved.get("nickname", "")

        # Load emotion history
        hist = self.memory.context.get("emotion_history", [])
        if isinstance(hist, list):
            self._emotion_history = hist[-500:]

    def _save_state(self):
        self.memory.set_context_value("relationship_state", self.state.to_dict())
        self.memory.set_context_value("emotion_history", self._emotion_history[-200:])
