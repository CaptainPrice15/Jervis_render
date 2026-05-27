"""Per-agent learning from task completions."""
from __future__ import annotations
from jarvis_ai.system_logger import trace_class

import hashlib
import json
import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Optional


@dataclass
@trace_class
class SuccessPattern:
    """A successful task pattern for reuse."""
    agent_name: str
    task_signature: str  # Hash of task keywords
    task_preview: str
    approach: str
    result_preview: str
    success_count: int = 1
    last_used: str = field(default_factory=lambda: datetime.now().isoformat())
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())


@dataclass
@trace_class
class AgentSkillStats:
    """Statistics for an agent's skills."""
    agent_name: str
    total_tasks: int = 0
    successful_tasks: int = 0
    failed_tasks: int = 0
    patterns_learned: int = 0
    avg_duration_seconds: float = 0.0
    common_error_types: dict[str, int] = field(default_factory=dict)


@trace_class
class AgentSkillMemory:
    """Per-agent learning from successful task completions."""
    
    def __init__(self, storage_path: Optional[Path] = None, max_patterns_per_agent: int = 50):
        self.storage_path = storage_path or Path.home() / ".jarvis" / "agent_skills"
        self.storage_path.mkdir(parents=True, exist_ok=True)
        self.max_patterns_per_agent = max_patterns_per_agent
        
        # In-memory caches
        self._patterns: dict[str, list[SuccessPattern]] = {}  # agent_name -> patterns
        self._stats: dict[str, AgentSkillStats] = {}
        self._loaded = False
    
    def _ensure_loaded(self) -> None:
        """Load patterns from disk on first access."""
        if self._loaded:
            return
        
        try:
            patterns_file = self.storage_path / "patterns.json"
            if patterns_file.exists():
                data = json.loads(patterns_file.read_text())
                for agent_name, patterns in data.get("patterns", {}).items():
                    self._patterns[agent_name] = [
                        SuccessPattern(**p) for p in patterns
                    ]
                for agent_name, stats in data.get("stats", {}).items():
                    self._stats[agent_name] = AgentSkillStats(**stats)
        except Exception:
            pass
        
        self._loaded = True
    
    def _save(self) -> None:
        """Persist patterns to disk."""
        try:
            data = {
                "patterns": {
                    name: [p.__dict__ for p in patterns]
                    for name, patterns in self._patterns.items()
                },
                "stats": {
                    name: s.__dict__ for name, s in self._stats.items()
                },
            }
            patterns_file = self.storage_path / "patterns.json"
            patterns_file.write_text(json.dumps(data, indent=2))
        except Exception:
            pass
    
    def _extract_signature(self, task: str) -> str:
        """Extract a signature hash from task keywords."""
        # Remove common words, extract key terms
        words = re.findall(r'\b[a-zA-Z]{3,}\b', task.lower())
        keywords = sorted(set(w for w in words if w not in {
            "the", "and", "for", "that", "this", "with", "from", "your", "are",
        }))
        key_text = " ".join(keywords[:10])
        return hashlib.md5(key_text.encode()).hexdigest()[:12]
    
    def _extract_pattern(self, task: str, approach: str) -> str:
        """Extract a reusable pattern from task and approach."""
        # Combine task structure with approach summary
        task_words = set(re.findall(r'\b[a-zA-Z]{4,}\b', task.lower()))
        approach_words = set(re.findall(r'\b[a-zA-Z]{4,}\b', approach.lower()))
        shared = task_words & approach_words
        
        # Create pattern description
        pattern = f"keywords:{','.join(sorted(shared)[:5])}"
        return pattern
    
    def record_success(
        self,
        agent_name: str,
        task: str,
        approach: str,
        result: str,
        duration_seconds: float = 0.0,
    ) -> None:
        """Store a successful pattern for future reuse."""
        self._ensure_loaded()
        
        signature = self._extract_signature(task)
        patterns = self._patterns.setdefault(agent_name, [])
        
        # Update stats
        stats = self._stats.setdefault(agent_name, AgentSkillStats(agent_name=agent_name))
        stats.total_tasks += 1
        stats.successful_tasks += 1
        if duration_seconds > 0:
            # Running average
            stats.avg_duration_seconds = (
                (stats.avg_duration_seconds * (stats.successful_tasks - 1) + duration_seconds)
                / stats.successful_tasks
            )
        
        # Find existing pattern or create new
        for p in patterns:
            if p.task_signature == signature:
                p.success_count += 1
                p.last_used = datetime.now().isoformat()
                self._save()
                return
        
        # New pattern
        pattern = SuccessPattern(
            agent_name=agent_name,
            task_signature=signature,
            task_preview=task[:200],
            approach=approach[:500],
            result_preview=result[:200],
        )
        
        patterns.append(pattern)
        stats.patterns_learned = len(patterns)
        
        # Prune if needed
        if len(patterns) > self.max_patterns_per_agent:
            # Keep most successful and recent
            patterns.sort(key=lambda p: (p.success_count, p.last_used), reverse=True)
            self._patterns[agent_name] = patterns[:self.max_patterns_per_agent]
        
        self._save()
    
    def record_failure(
        self,
        agent_name: str,
        task: str,
        error: str,
        error_type: Optional[str] = None,
    ) -> None:
        """Record a failure for learning."""
        self._ensure_loaded()
        
        stats = self._stats.setdefault(agent_name, AgentSkillStats(agent_name=agent_name))
        stats.total_tasks += 1
        stats.failed_tasks += 1
        
        if error_type:
            stats.common_error_types[error_type] = stats.common_error_types.get(error_type, 0) + 1
        
        self._save()
    
    def suggest_approach(self, agent_name: str, task: str) -> Optional[str]:
        """Retrieve similar past successful approaches."""
        self._ensure_loaded()
        
        patterns = self._patterns.get(agent_name, [])
        if not patterns:
            return None
        
        signature = self._extract_signature(task)
        
        # Exact match
        for p in patterns:
            if p.task_signature == signature:
                return p.approach
        
        # Partial match by keywords
        task_words = set(re.findall(r'\b[a-zA-Z]{4,}\b', task.lower()))
        
        scored = []
        for p in patterns:
            pattern_words = set(re.findall(r'\b[a-zA-Z]{4,}\b', p.task_preview.lower()))
            overlap = len(task_words & pattern_words)
            if overlap > 0:
                scored.append((overlap * p.success_count, p))
        
        if scored:
            scored.sort(reverse=True)
            return scored[0][1].approach
        
        return None
    
    def get_similar_tasks(self, agent_name: str, task: str, limit: int = 3) -> list[dict[str, Any]]:
        """Find similar past tasks."""
        self._ensure_loaded()
        
        patterns = self._patterns.get(agent_name, [])
        task_words = set(re.findall(r'\b[a-zA-Z]{4,}\b', task.lower()))
        
        scored = []
        for p in patterns:
            pattern_words = set(re.findall(r'\b[a-zA-Z]{4,}\b', p.task_preview.lower()))
            overlap = len(task_words & pattern_words)
            if overlap > 0:
                scored.append({
                    "task": p.task_preview,
                    "approach": p.approach,
                    "success_count": p.success_count,
                    "similarity": overlap,
                })
        
        scored.sort(key=lambda x: x["similarity"], reverse=True)
        return scored[:limit]
    
    def get_agent_stats(self, agent_name: str) -> Optional[AgentSkillStats]:
        """Get statistics for an agent."""
        self._ensure_loaded()
        return self._stats.get(agent_name)
    
    def get_all_stats(self) -> dict[str, AgentSkillStats]:
        """Get statistics for all agents."""
        self._ensure_loaded()
        return self._stats
    
    def clear_agent_patterns(self, agent_name: str) -> int:
        """Clear all patterns for an agent. Returns count cleared."""
        count = len(self._patterns.get(agent_name, []))
        self._patterns.pop(agent_name, None)
        self._stats.pop(agent_name, None)
        self._save()
        return count
