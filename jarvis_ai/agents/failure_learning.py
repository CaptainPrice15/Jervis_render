"""Persistent failure learning with pattern-based recovery.

Enhances the failure pattern recognition with:
- Persistent storage of failure patterns across sessions
- Learning which recovery strategies work for which patterns
- Suggesting recovery strategies based on historical success

Requirements: 21.2+
"""
from __future__ import annotations
from jarvis_ai.system_logger import trace_class

import hashlib
import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Optional, TYPE_CHECKING

from jarvis_ai.agents.failure import (
    FailurePattern,
    FailureContext,
    FailureCategory,
    FailurePatternRecognizer,
)

if TYPE_CHECKING:
    from jarvis_ai.interfaces.memory import IMemoryStore


@dataclass
class RecoveryRecord:
    """Record of a recovery attempt for a failure."""
    strategy: str
    success: bool
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat(timespec="seconds"))
    agent_id: Optional[str] = None
    notes: str = ""


@dataclass
class LearnedPattern:
    """A failure pattern with learned recovery strategies."""
    signature: str
    category: FailureCategory
    description: str
    occurrences: int = 1
    successful_recoveries: list[str] = field(default_factory=list)
    failed_recoveries: list[str] = field(default_factory=list)
    recovery_stats: dict[str, dict] = field(default_factory=dict)  # strategy -> {success, fail}
    last_seen: str = field(default_factory=lambda: datetime.now().isoformat(timespec="seconds"))
    created_at: str = field(default_factory=lambda: datetime.now().isoformat(timespec="seconds"))
    
    def record_recovery(self, strategy: str, success: bool, notes: str = "") -> None:
        """Record a recovery attempt."""
        if success:
            if strategy not in self.successful_recoveries:
                self.successful_recoveries.append(strategy)
        else:
            if strategy not in self.failed_recoveries:
                self.failed_recoveries.append(strategy)
        
        # Update stats
        stats = self.recovery_stats.setdefault(strategy, {"success": 0, "fail": 0, "total": 0})
        if success:
            stats["success"] += 1
        else:
            stats["fail"] += 1
        stats["total"] += 1
        
        self.last_seen = datetime.now().isoformat(timespec="seconds")
    
    def best_recovery_strategy(self) -> Optional[str]:
        """Get the most successful recovery strategy."""
        if not self.recovery_stats:
            # Fall back to first successful recovery
            return self.successful_recoveries[0] if self.successful_recoveries else None
        
        # Find strategy with best success rate
        best_strategy = None
        best_rate = -1.0
        
        for strategy, stats in self.recovery_stats.items():
            if stats["total"] > 0:
                rate = stats["success"] / stats["total"]
                if rate > best_rate:
                    best_rate = rate
                    best_strategy = strategy
        
        return best_strategy
    
    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for persistence."""
        return {
            "signature": self.signature,
            "category": self.category.value,
            "description": self.description,
            "occurrences": self.occurrences,
            "successful_recoveries": self.successful_recoveries,
            "failed_recoveries": self.failed_recoveries,
            "recovery_stats": self.recovery_stats,
            "last_seen": self.last_seen,
            "created_at": self.created_at,
        }
    
    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "LearnedPattern":
        """Create from dictionary."""
        return cls(
            signature=data["signature"],
            category=FailureCategory(data["category"]),
            description=data["description"],
            occurrences=data.get("occurrences", 1),
            successful_recoveries=data.get("successful_recoveries", []),
            failed_recoveries=data.get("failed_recoveries", []),
            recovery_stats=data.get("recovery_stats", {}),
            last_seen=data.get("last_seen", datetime.now().isoformat(timespec="seconds")),
            created_at=data.get("created_at", datetime.now().isoformat(timespec="seconds")),
        )


@trace_class
class FailureLearner:
    """Learns from failures across sessions to improve recovery strategies.
    
    Key features:
    - Persists failure patterns to memory for cross-session learning
    - Tracks which recovery strategies work for which patterns
    - Suggests recovery strategies based on historical success
    - Integrates with FailurePatternRecognizer for real-time analysis
    """
    
    DEFAULT_STRATEGIES = {
        FailureCategory.RESOURCE: [
            "retry_with_delay",
            "reduce_scope",
            "free_resources",
        ],
        FailureCategory.EXTERNAL: [
            "retry_with_backoff",
            "use_fallback",
            "cache_result",
        ],
        FailureCategory.CONFIGURATION: [
            "validate_config",
            "use_defaults",
            "prompt_user",
        ],
        FailureCategory.LOGIC: [
            "simplify_task",
            "use_alternative_approach",
            "request_clarification",
        ],
    }
    
    def __init__(
        self,
        memory: Optional["IMemoryStore"] = None,
        recognizer: Optional[FailurePatternRecognizer] = None,
    ):
        self.memory = memory
        self.recognizer = recognizer or FailurePatternRecognizer()
        self.patterns: dict[str, LearnedPattern] = {}
        self._load_patterns()
    
    def _load_patterns(self) -> None:
        """Load learned patterns from memory."""
        if not self.memory:
            return
        
        stored = self.memory.context.get("failure_learned_patterns", {})
        for sig, data in stored.items():
            try:
                self.patterns[sig] = LearnedPattern.from_dict(data)
            except Exception as e:
                logging.warning(f"Failed to load failure pattern {sig}: {e}")
    
    def _save_patterns(self) -> None:
        """Persist learned patterns to memory."""
        if not self.memory:
            return
        
        data = {sig: p.to_dict() for sig, p in self.patterns.items()}
        self.memory.set_context_value("failure_learned_patterns", data)
    
    def compute_signature(self, error: str, task: str) -> str:
        """Compute a stable signature for an error+task combination."""
        error_type = error.split(":")[0] if ":" in error else error[:30]
        task_type = task.split()[0] if task else "unknown"
        
        # Normalize and hash
        combined = f"{error_type.lower()}:{task_type.lower()}"
        return hashlib.md5(combined.encode()).hexdigest()[:12]
    
    async def analyze_and_learn(
        self,
        context: FailureContext,
    ) -> tuple[Optional[FailurePattern], Optional[str]]:
        """Analyze a failure and return suggested recovery strategy.
        
        Args:
            context: The failure context.
            
        Returns:
            Tuple of (pattern, suggested_strategy) or (pattern, None).
        """
        # Get pattern from recognizer
        pattern = await self.recognizer.analyze_failure(context)
        
        # Compute signature
        sig = self.compute_signature(context.error, context.task)
        
        # Check if we have learned pattern
        learned = self.patterns.get(sig)
        
        if learned:
            learned.occurrences += 1
            learned.last_seen = datetime.now().isoformat(timespec="seconds")
            self._save_patterns()
            
            # Return best strategy
            strategy = learned.best_recovery_strategy()
            return (pattern, strategy)
        
        # Create new learned pattern
        category = self.recognizer.categorize_failure(context.error, context.state)
        learned = LearnedPattern(
            signature=sig,
            category=category,
            description=context.error[:100],
            occurrences=1,
        )
        
        self.patterns[sig] = learned
        self._save_patterns()
        
        # Return default strategy for category
        defaults = self.DEFAULT_STRATEGIES.get(category, [])
        strategy = defaults[0] if defaults else None
        
        return (pattern, strategy)
    
    def record_recovery(
        self,
        error: str,
        task: str,
        strategy: str,
        success: bool,
        notes: str = "",
    ) -> None:
        """Record a recovery attempt for future learning.
        
        Args:
            error: The error that occurred.
            task: The task that failed.
            strategy: The recovery strategy used.
            success: Whether the recovery succeeded.
            notes: Optional notes about the recovery.
        """
        sig = self.compute_signature(error, task)
        
        learned = self.patterns.get(sig)
        if not learned:
            # Create pattern on-demand
            category = FailureCategory.LOGIC  # Default
            for cat, indicators in [
                (FailureCategory.RESOURCE, ["memory", "cpu", "timeout"]),
                (FailureCategory.EXTERNAL, ["api", "network", "connection"]),
                (FailureCategory.CONFIGURATION, ["config", "credential", "missing"]),
            ]:
                if any(ind in error.lower() for ind in indicators):
                    category = cat
                    break
            
            learned = LearnedPattern(
                signature=sig,
                category=category,
                description=error[:100],
            )
            self.patterns[sig] = learned
        
        learned.record_recovery(strategy, success, notes)
        self._save_patterns()
    
    def suggest_recovery(self, error: str, task: str) -> Optional[str]:
        """Suggest the best recovery strategy for a failure.
        
        Args:
            error: The error message.
            task: The task that failed.
            
        Returns:
            Suggested strategy or None.
        """
        sig = self.compute_signature(error, task)
        learned = self.patterns.get(sig)
        
        if learned:
            return learned.best_recovery_strategy()
        
        # Fall back to category defaults
        for category, indicators in [
            (FailureCategory.RESOURCE, ["memory", "cpu", "timeout", "resource"]),
            (FailureCategory.EXTERNAL, ["api", "network", "connection", "service"]),
            (FailureCategory.CONFIGURATION, ["config", "credential", "missing", "invalid"]),
        ]:
            if any(ind in error.lower() for ind in indicators):
                defaults = self.DEFAULT_STRATEGIES.get(category, [])
                return defaults[0] if defaults else None
        
        return "retry_with_delay"  # Universal fallback
    
    def get_pattern_stats(self) -> dict[str, Any]:
        """Get statistics about learned patterns."""
        total = len(self.patterns)
        by_category: dict[str, int] = {}
        total_recoveries = 0
        successful_recoveries = 0
        
        for pattern in self.patterns.values():
            cat = pattern.category.value
            by_category[cat] = by_category.get(cat, 0) + 1
            
            for strategy, stats in pattern.recovery_stats.items():
                total_recoveries += stats["total"]
                successful_recoveries += stats["success"]
        
        return {
            "total_patterns": total,
            "by_category": by_category,
            "total_recovery_attempts": total_recoveries,
            "successful_recoveries": successful_recoveries,
            "success_rate": successful_recoveries / max(1, total_recoveries),
            "patterns_with_known_fix": sum(
                1 for p in self.patterns.values() if p.successful_recoveries
            ),
        }
    
    def get_most_common_patterns(self, limit: int = 5) -> list[LearnedPattern]:
        """Get the most frequently occurring patterns."""
        sorted_patterns = sorted(
            self.patterns.values(),
            key=lambda p: p.occurrences,
            reverse=True,
        )
        return sorted_patterns[:limit]
    
    def cleanup_old_patterns(self, days_old: int = 30) -> int:
        """Remove patterns not seen in a while."""
        cutoff = datetime.now() - timedelta(days=days_old)
        
        to_remove = []
        for sig, pattern in self.patterns.items():
            try:
                last_seen = datetime.fromisoformat(pattern.last_seen)
                if last_seen < cutoff:
                    to_remove.append(sig)
            except ValueError:
                pass
        
        for sig in to_remove:
            del self.patterns[sig]
        
        if to_remove:
            self._save_patterns()
        
        return len(to_remove)
