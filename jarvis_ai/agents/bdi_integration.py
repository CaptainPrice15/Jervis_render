"""Integration layer between BDI Brain and LocalBrain.

Provides a seamless integration that enhances LocalBrain's reasoning
with BDI cognitive architecture (Beliefs, Desires, Intentions).
"""
from __future__ import annotations
from jarvis_ai.system_logger import trace_class

from dataclasses import dataclass, field
from typing import Any, Optional, TYPE_CHECKING

if TYPE_CHECKING:
    from jarvis_ai.brain import LocalBrain, BrainContext
    from jarvis_ai.agents.bdi import BDIBrain, Desire, Intention
    from jarvis_ai.interfaces.memory import IMemoryStore


@dataclass
class EnhancedBrainContext:
    """Extended brain context with BDI elements."""
    base_context: "BrainContext"
    bdi_summary: dict[str, Any] = field(default_factory=dict)
    active_desires: list[dict] = field(default_factory=list)
    current_intention: Optional[dict] = None
    relevant_beliefs: list[dict] = field(default_factory=list)
    suggested_plan: Optional[list[str]] = None


@trace_class
class BDIIntegratedBrain:
    """Wrapper that integrates BDI reasoning with LocalBrain.
    
    Usage:
        local_brain = LocalBrain()
        bdi_brain = BDIBrain(memory)
        integrated = BDIIntegratedBrain(local_brain, bdi_brain)
        
        # Use integrated brain for enhanced reasoning
        ctx = integrated.prepare(user_text, messages, memory)
    """
    
    def __init__(
        self,
        local_brain: "LocalBrain",
        bdi_brain: "BDIBrain",
    ):
        self.local_brain = local_brain
        self.bdi_brain = bdi_brain
    
    def prepare(
        self,
        user_text: str,
        messages: list[dict[str, Any]],
        memory: "IMemoryStore",
        life_state: dict | None = None,
    ) -> tuple[Any, EnhancedBrainContext]:
        """Prepare enhanced brain context with BDI reasoning.
        
        Returns:
            Tuple of (base_context, enhanced_context) where enhanced_context
            contains BDI-specific additions.
        """
        # Get base context from LocalBrain
        base_ctx = self.local_brain.prepare(user_text, messages, memory, life_state)
        
        # Extract beliefs from user text
        self.bdi_brain.extract_beliefs_from_text(user_text)
        
        # Check if this is a goal/request
        if self._is_goal_request(user_text, base_ctx.intent):
            # Add as desire
            priority = self.bdi_brain.infer_priority(user_text)
            desire = self.bdi_brain.add_desire(
                goal=base_ctx.resolved_user_text or user_text,
                priority=priority,
                created_by="user",
            )
            
            # Generate plan options
            plan_options = self.bdi_brain.generate_plan_options(user_text)
            best_plan = None
            
            if plan_options:
                # Evaluate plans
                best_plan = max(
                    plan_options,
                    key=lambda p: self.bdi_brain.evaluate_plan_feasibility(p),
                )
                
                # Create intention if we have a plan
                self.bdi_brain.create_intention(desire, best_plan)
        
        # Gather BDI context
        bdi_summary = self.bdi_brain.get_context_summary()
        active_desires = [
            {"id": d.id, "goal": d.goal[:60], "priority": d.priority}
            for d in self.bdi_brain.get_active_desires()[:5]
        ]
        
        current_intention = None
        active_intention = self.bdi_brain.get_active_intention()
        if active_intention:
            current_intention = {
                "desire_id": active_intention.desire_id,
                "current_step": active_intention.current_step,
                "total_steps": len(active_intention.plan),
                "progress": active_intention.progress_percent(),
            }
        
        relevant_beliefs = [
            {"proposition": b.proposition, "confidence": b.confidence}
            for b in self.bdi_brain.query_beliefs(user_text)
        ]
        
        # Create enhanced context
        enhanced = EnhancedBrainContext(
            base_context=base_ctx,
            bdi_summary=bdi_summary,
            active_desires=active_desires,
            current_intention=current_intention,
            relevant_beliefs=relevant_beliefs,
            suggested_plan=best_plan,
        )
        
        return base_ctx, enhanced
    
    def _is_goal_request(self, text: str, intent: str) -> bool:
        """Determine if the text represents a goal/request."""
        goal_intents = {
            "code_write", "web_research", "learning_request",
            "automation_create", "system_control_set",
        }
        
        if intent in goal_intents:
            return True
        
        # Check for action verbs
        action_verbs = [
            "create", "build", "make", "implement", "write",
            "research", "find", "analyze", "develop", "design",
            "fix", "solve", "optimize", "improve",
        ]
        
        text_lower = text.lower()
        return any(verb in text_lower for verb in action_verbs)
    
    def advance_intention(self, result: Any = None) -> None:
        """Advance the current intention."""
        active = self.bdi_brain.get_active_intention()
        if active:
            self.bdi_brain.advance_intention(active.desire_id, result)
    
    def get_next_step(self) -> Optional[str]:
        """Get the next step from the current intention."""
        action = self.bdi_brain.select_next_action()
        if action:
            intention, step = action
            return step
        return None
    
    def commit_context(self, memory: "IMemoryStore", context: Any) -> None:
        """Commit brain context to memory."""
        self.local_brain.commit(memory, context)
    
    def record_outcome(self, success: bool, error: str = "") -> None:
        """Record the outcome of the current intention."""
        active = self.bdi_brain.get_active_intention()
        if active:
            if success:
                # Mark desire as achieved
                self.bdi_brain.update_desire_status(active.desire_id, "achieved")
            else:
                # Mark intention as failed
                self.bdi_brain.fail_intention(active.desire_id, error)


def enhance_brain_context(
    base_context: "BrainContext",
    bdi_brain: "BDIBrain",
) -> dict[str, Any]:
    """Standalone function to enhance an existing BrainContext with BDI data.
    
    Use this when you can't replace the brain instance.
    """
    bdi_summary = bdi_brain.get_context_summary()
    
    # Get relevant beliefs
    beliefs = bdi_brain.query_beliefs(base_context.raw_user_text)
    
    # Get active desires
    desires = bdi_brain.get_active_desires()
    
    # Build enhancement
    enhancement = {
        "bdi": {
            "beliefs_count": bdi_summary["total_beliefs"],
            "high_confidence_beliefs": bdi_summary["high_confidence_beliefs"],
            "active_desires": bdi_summary["active_desires"],
            "current_intention": bdi_summary["current_intention"],
        },
        "relevant_beliefs": [
            {"prop": b.proposition, "conf": b.confidence}
            for b in beliefs[:3]
        ],
        "top_desires": [
            {"goal": d.goal[:50], "priority": d.priority}
            for d in desires[:3]
        ],
    }
    
    return enhancement
