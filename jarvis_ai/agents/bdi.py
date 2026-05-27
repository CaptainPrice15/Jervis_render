"""Belief-Desire-Intention (BDI) cognitive architecture for agentic reasoning."""
from __future__ import annotations
from jarvis_ai.system_logger import trace_class

import logging
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Optional, TYPE_CHECKING

if TYPE_CHECKING:
    from jarvis_ai.interfaces.memory import IMemoryStore


@dataclass(slots=True)
class Belief:
    """A belief held by the agent with confidence level."""
    proposition: str
    confidence: float  # 0.0 to 1.0
    source: str  # user, observation, inference, learning
    evidence: list[str] = field(default_factory=list)
    created_at: str = field(default_factory=lambda: datetime.now().isoformat(timespec="seconds"))
    last_updated: str = field(default_factory=lambda: datetime.now().isoformat(timespec="seconds"))
    access_count: int = 0
    
    def update_confidence(self, new_evidence: str, supports: bool) -> None:
        """Update belief confidence based on new evidence."""
        self.evidence.append(new_evidence)
        
        # Bayesian-style update (simplified)
        if supports:
            self.confidence = min(1.0, self.confidence + 0.1)
        else:
            self.confidence = max(0.0, self.confidence - 0.15)
        
        self.last_updated = datetime.now().isoformat(timespec="seconds")


@dataclass(slots=True)
class Desire:
    """A goal the agent wants to achieve."""
    id: str
    goal: str
    priority: float  # 0.0 to 1.0
    deadline: Optional[str] = None
    created_by: str = "user"  # user, system, agent, self
    status: str = "pending"  # pending, active, achieved, abandoned
    created_at: str = field(default_factory=lambda: datetime.now().isoformat(timespec="seconds"))
    
    def is_expired(self) -> bool:
        """Check if desire deadline has passed."""
        if not self.deadline:
            return False
        try:
            return datetime.now() > datetime.fromisoformat(self.deadline)
        except ValueError:
            return False


@dataclass(slots=True)
class Intention:
    """A committed plan to achieve a desire."""
    desire_id: str
    plan: list[str]  # Sequence of steps
    current_step: int = 0
    status: str = "pending"  # pending, executing, suspended, completed, failed
    assigned_agent: Optional[str] = None
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    results: dict[str, Any] = field(default_factory=dict)
    
    def progress_percent(self) -> float:
        """Calculate plan progress."""
        if not self.plan:
            return 0.0
        return (self.current_step / len(self.plan)) * 100.0
    
    def current_task(self) -> Optional[str]:
        """Get current task description."""
        if self.current_step < len(self.plan):
            return self.plan[self.current_step]
        return None
    
    def advance(self, result: Any = None) -> None:
        """Move to next step."""
        if result is not None and self.current_step < len(self.plan):
            self.results[self.plan[self.current_step]] = result
        self.current_step += 1
        if self.current_step >= len(self.plan):
            self.status = "completed"
            self.completed_at = datetime.now().isoformat(timespec="seconds")


@trace_class
class BDIBrain:
    """Belief-Desire-Intention reasoning engine for agentic decision making."""
    
    # Patterns for belief extraction
    BELIEF_PATTERNS = [
        (re.compile(r"user (?:likes|prefers|wants) (.+)", re.I), 0.8),
        (re.compile(r"user (?:is|works on|studying) (.+)", re.I), 0.7),
        (re.compile(r"(?:i know|i learned) (?:that )?(.+)", re.I), 0.75),
        (re.compile(r"(?:the|this) (.+?) is (.+)", re.I), 0.6),
    ]
    
    # Goal keywords for desire detection
    GOAL_KEYWORDS = {
        "high": ["urgent", "critical", "asap", "immediately", "important"],
        "medium": ["need", "want", "should", "create", "build", "implement"],
        "low": ["maybe", "eventually", "sometime", "consider"],
    }
    
    def __init__(self, memory: Optional["IMemoryStore"] = None):
        self.beliefs: dict[str, Belief] = {}
        self.desires: dict[str, Desire] = {}
        self.intentions: dict[str, Intention] = {}
        self.memory = memory
        
        # Load from memory if available
        self._load_state()
    
    def _load_state(self) -> None:
        """Load BDI state from memory."""
        if not self.memory:
            return
        
        # Load beliefs from memory context
        stored_beliefs = self.memory.context.get("bdi_beliefs", {})
        for prop, data in stored_beliefs.items():
            self.beliefs[prop] = Belief(
                proposition=data.get("proposition", prop),
                confidence=data.get("confidence", 0.5),
                source=data.get("source", "stored"),
                evidence=data.get("evidence", []),
                last_updated=data.get("last_updated", ""),
                access_count=data.get("access_count", 0),
            )
    
    def _save_state(self) -> None:
        """Persist BDI state to memory."""
        if not self.memory:
            return
        
        beliefs_data = {
            prop: {
                "proposition": b.proposition,
                "confidence": b.confidence,
                "source": b.source,
                "evidence": b.evidence[-5:],  # Keep last 5
                "last_updated": b.last_updated,
                "access_count": b.access_count,
            }
            for prop, b in self.beliefs.items()
        }
        self.memory.set_context_value("bdi_beliefs", beliefs_data)
    
    # ==================== Belief Operations ====================
    
    def add_belief(
        self,
        proposition: str,
        confidence: float,
        source: str,
        evidence: Optional[str] = None,
    ) -> Belief:
        """Add or update a belief."""
        # Normalize proposition
        prop_key = proposition.lower().strip()
        
        existing = self.beliefs.get(prop_key)
        if existing:
            # Update existing belief
            if evidence:
                existing.evidence.append(evidence)
            existing.last_updated = datetime.now().isoformat(timespec="seconds")
            existing.access_count += 1
            
            # Fuse confidence
            existing.confidence = (existing.confidence + confidence) / 2
        else:
            # Create new belief
            self.beliefs[prop_key] = Belief(
                proposition=proposition,
                confidence=confidence,
                source=source,
                evidence=[evidence] if evidence else [],
            )
        
        self._save_state()
        return self.beliefs[prop_key]
    
    def get_belief(self, proposition: str) -> Optional[Belief]:
        """Get a belief by proposition."""
        prop_key = proposition.lower().strip()
        belief = self.beliefs.get(prop_key)
        if belief:
            belief.access_count += 1
        return belief
    
    def query_beliefs(self, topic: str, min_confidence: float = 0.5) -> list[Belief]:
        """Get all beliefs related to a topic."""
        topic_lower = topic.lower()
        return [
            b for b in self.beliefs.values()
            if topic_lower in b.proposition.lower() and b.confidence >= min_confidence
        ]
    
    def extract_beliefs_from_text(self, text: str, source: str = "conversation") -> list[Belief]:
        """Extract beliefs from natural language text."""
        extracted = []
        
        for pattern, base_conf in self.BELIEF_PATTERNS:
            matches = pattern.findall(text)
            for match in matches:
                if isinstance(match, tuple):
                    match = " ".join(match)
                belief = self.add_belief(
                    proposition=match.strip(),
                    confidence=base_conf,
                    source=source,
                    evidence=text[:100],
                )
                extracted.append(belief)
        
        return extracted
    
    # ==================== Desire Operations ====================
    
    def add_desire(
        self,
        goal: str,
        priority: float = 0.5,
        deadline: Optional[datetime] = None,
        created_by: str = "user",
    ) -> Desire:
        """Add a new desire."""
        import uuid
        desire_id = f"d_{uuid.uuid4().hex[:8]}"
        
        desire = Desire(
            id=desire_id,
            goal=goal,
            priority=priority,
            deadline=deadline.isoformat() if deadline else None,
            created_by=created_by,
        )
        
        self.desires[desire_id] = desire
        return desire
    
    def get_active_desires(self) -> list[Desire]:
        """Get all active desires sorted by priority."""
        active = [
            d for d in self.desires.values()
            if d.status == "pending" and not d.is_expired()
        ]
        return sorted(active, key=lambda d: d.priority, reverse=True)
    
    def infer_priority(self, goal: str) -> float:
        """Infer desire priority from goal text."""
        goal_lower = goal.lower()
        
        for level, keywords in self.GOAL_KEYWORDS.items():
            for kw in keywords:
                if kw in goal_lower:
                    if level == "high":
                        return 0.9
                    elif level == "medium":
                        return 0.6
                    else:
                        return 0.3
        
        # Default priority based on complexity
        word_count = len(goal.split())
        if word_count > 15:
            return 0.7
        elif word_count > 8:
            return 0.5
        return 0.4
    
    def update_desire_status(self, desire_id: str, status: str) -> None:
        """Update desire status."""
        desire = self.desires.get(desire_id)
        if desire:
            desire.status = status
    
    # ==================== Intention Operations ====================
    
    def create_intention(
        self,
        desire: Desire,
        plan: list[str],
        assigned_agent: Optional[str] = None,
    ) -> Intention:
        """Create an intention (commitment to a plan)."""
        intention = Intention(
            desire_id=desire.id,
            plan=plan,
            assigned_agent=assigned_agent,
            status="pending",
        )
        
        self.intentions[desire.id] = intention
        desire.status = "active"
        
        return intention
    
    def get_active_intention(self) -> Optional[Intention]:
        """Get the currently executing intention."""
        for intention in self.intentions.values():
            if intention.status == "executing":
                return intention
        return None
    
    def start_intention(self, desire_id: str) -> None:
        """Mark an intention as executing."""
        intention = self.intentions.get(desire_id)
        if intention:
            intention.status = "executing"
            intention.started_at = datetime.now().isoformat(timespec="seconds")
    
    def advance_intention(self, desire_id: str, result: Any = None) -> None:
        """Advance intention to next step."""
        intention = self.intentions.get(desire_id)
        if intention and intention.status == "executing":
            intention.advance(result)
    
    def suspend_intention(self, desire_id: str, reason: str = "") -> None:
        """Suspend an intention."""
        intention = self.intentions.get(desire_id)
        if intention:
            intention.status = "suspended"
            intention.results["_suspension_reason"] = reason
    
    def fail_intention(self, desire_id: str, error: str) -> None:
        """Mark intention as failed."""
        intention = self.intentions.get(desire_id)
        if intention:
            intention.status = "failed"
            intention.results["_error"] = error
            
            # Also update desire
            desire = self.desires.get(desire_id)
            if desire:
                desire.status = "abandoned"
    
    # ==================== Deliberation ====================
    
    def deliberate(self) -> list[tuple[Desire, float]]:
        """
        Select which desires to pursue based on beliefs.
        Returns list of (desire, adjusted_priority) tuples.
        """
        active = self.get_active_desires()
        scored = []
        
        for desire in active:
            score = desire.priority
            
            # Check for supporting beliefs
            supporting = self.query_beliefs(desire.goal, min_confidence=0.5)
            if supporting:
                # Boost priority based on belief confidence
                belief_boost = sum(b.confidence for b in supporting) / 10
                score = min(1.0, score + belief_boost)
            
            # Check for conflicting intentions
            for intention in self.intentions.values():
                if intention.status == "executing":
                    # Slight penalty for competing goals
                    score = max(0.1, score - 0.1)
            
            # Check deadline urgency
            if desire.deadline:
                try:
                    deadline_dt = datetime.fromisoformat(desire.deadline)
                    time_until = (deadline_dt - datetime.now()).total_seconds()
                    if time_until < 3600:  # Less than 1 hour
                        score = min(1.0, score + 0.3)
                    elif time_until < 86400:  # Less than 1 day
                        score = min(1.0, score + 0.1)
                except ValueError:
                    pass
            
            scored.append((desire, score))
        
        return sorted(scored, key=lambda x: x[1], reverse=True)
    
    def select_next_action(self) -> Optional[tuple[Intention, str]]:
        """
        Select the next action to execute.
        Returns (intention, next_step) or None if no actions pending.
        """
        # Check for executing intention first
        executing = self.get_active_intention()
        if executing:
            current = executing.current_task()
            if current:
                return (executing, current)
        
        # Find highest priority pending intention
        pending = [
            i for i in self.intentions.values()
            if i.status == "pending"
        ]
        
        if not pending:
            return None
        
        # Sort by desire priority
        pending.sort(
            key=lambda i: self.desires.get(i.desire_id, Desire("", "", 0)).priority,
            reverse=True
        )
        
        next_intention = pending[0]
        return (next_intention, next_intention.plan[0] if next_intention.plan else None)
    
    # ==================== Reasoning Helpers ====================
    
    def generate_plan_options(self, goal: str) -> list[list[str]]:
        """Generate multiple plan options for a goal."""
        # Simple template-based plan generation
        goal_lower = goal.lower()
        
        plans = []
        
        if "research" in goal_lower or "find" in goal_lower:
            plans.append([
                "Identify key search terms",
                "Execute web search",
                "Analyze results",
                "Synthesize findings",
            ])
            plans.append([
                "Query knowledge base",
                "Search documentation",
                "Compile summary",
            ])
        
        elif "code" in goal_lower or "implement" in goal_lower or "build" in goal_lower:
            plans.append([
                "Analyze requirements",
                "Design architecture",
                "Implement core logic",
                "Add error handling",
                "Test functionality",
            ])
            plans.append([
                "Research similar implementations",
                "Create prototype",
                "Iterate and refine",
            ])
        
        elif "analyze" in goal_lower or "data" in goal_lower:
            plans.append([
                "Collect data",
                "Clean and preprocess",
                "Perform analysis",
                "Generate visualizations",
                "Draw conclusions",
            ])
        
        else:
            # Generic plan
            plans.append([
                "Understand requirements",
                "Gather information",
                "Execute task",
                "Verify results",
            ])
        
        return plans
    
    def evaluate_plan_feasibility(self, plan: list[str]) -> float:
        """Evaluate how feasible a plan is (0.0 to 1.0)."""
        if not plan:
            return 0.0
        
        score = 0.5  # Base score
        
        # Bonus for reasonable step count
        if 3 <= len(plan) <= 7:
            score += 0.2
        elif len(plan) > 10:
            score -= 0.2  # Too complex
        
        # Check if we have supporting beliefs for plan steps
        for step in plan:
            relevant = self.query_beliefs(step, min_confidence=0.3)
            if relevant:
                score += 0.05
        
        # Check for resource constraints (simple heuristic)
        high_resource_steps = sum(1 for s in plan if any(
            kw in s.lower() for kw in ["download", "train", "process large", "analyze all"]
        ))
        score -= high_resource_steps * 0.1
        
        return max(0.0, min(1.0, score))
    
    def get_context_summary(self) -> dict[str, Any]:
        """Get summary of BDI state for context."""
        return {
            "total_beliefs": len(self.beliefs),
            "high_confidence_beliefs": sum(1 for b in self.beliefs.values() if b.confidence > 0.7),
            "active_desires": len(self.get_active_desires()),
            "executing_intentions": sum(1 for i in self.intentions.values() if i.status == "executing"),
            "top_desires": [
                {"goal": d.goal[:50], "priority": d.priority}
                for d in self.get_active_desires()[:3]
            ],
            "current_intention": (
                self.get_active_intention().desire_id
                if self.get_active_intention() else None
            ),
        }
