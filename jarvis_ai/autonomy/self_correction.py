"""Self-correction and failure analysis for autonomous execution."""
from __future__ import annotations
from jarvis_ai.system_logger import trace_class

import asyncio
import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional

from jarvis_ai.autonomy.dag import TaskNode


@dataclass
@trace_class
class FailureAnalysis:
    """Analysis of a task failure with recovery options."""
    task_id: str
    error: str
    error_type: str  # "timeout", "tool_error", "validation_failed", "resource", "unknown"
    is_recoverable: bool
    root_cause: str
    suggested_fix: str
    suggested_role: Optional[str] = None
    retry_count: int = 0
    max_retries: int = 2


@dataclass
@trace_class
class RecoveryAction:
    """Action to take for failure recovery."""
    action: str  # "retry", "retry_modified", "redelegate", "skip", "abort"
    modified_task: Optional[str] = None
    new_role: Optional[str] = None
    reason: str = ""


@trace_class
class SelfCorrectingExecutor:
    """Analyzes failures and repairs plans dynamically."""
    
    # Patterns for error classification
    ERROR_PATTERNS = {
        "timeout": [r"timeout", r"timed out", r"took too long"],
        "tool_error": [r"tool error", r"tool .* failed", r"error executing"],
        "validation_failed": [r"invalid", r"validation", r"expected", r"malformed"],
        "resource": [r"memory", r"disk", r"permission denied", r"access denied"],
        "network": [r"connection", r"network", r"dns", r"socket"],
    }
    
    # Recovery strategies by error type
    RECOVERY_STRATEGIES = {
        "timeout": {"action": "retry", "suggested_fix": "Increase timeout or simplify task"},
        "tool_error": {"action": "retry_modified", "suggested_fix": "Use alternative tool or approach"},
        "validation_failed": {"action": "retry_modified", "suggested_fix": "Fix input format or schema"},
        "resource": {"action": "redelegate", "suggested_fix": "Free resources or use different approach"},
        "network": {"action": "retry", "suggested_fix": "Retry with exponential backoff"},
        "unknown": {"action": "retry", "suggested_fix": "Try alternative approach"},
    }
    
    def __init__(self, backend: object = None):
        self.backend = backend
        self.failure_history: list[FailureAnalysis] = []
    
    def analyze_failure(
        self,
        node: TaskNode,
        error: str,
        context: dict[str, Any],
    ) -> FailureAnalysis:
        """Analyze a task failure and determine recovery options."""
        error_type = self._classify_error(error)
        strategy = self.RECOVERY_STRATEGIES.get(error_type, self.RECOVERY_STRATEGIES["unknown"])
        
        retry_count = context.get("retry_count", 0)
        is_recoverable = retry_count < 2  # Max 2 retries
        
        analysis = FailureAnalysis(
            task_id=node.id,
            error=error[:500],
            error_type=error_type,
            is_recoverable=is_recoverable,
            root_cause=self._extract_root_cause(error),
            suggested_fix=strategy["suggested_fix"],
            suggested_role=self._suggest_role(node, error_type),
            retry_count=retry_count,
        )
        
        self.failure_history.append(analysis)
        return analysis
    
    def get_recovery_action(self, analysis: FailureAnalysis) -> RecoveryAction:
        """Determine the recovery action for a failure."""
        strategy = self.RECOVERY_STRATEGIES.get(analysis.error_type, {})
        
        if not analysis.is_recoverable:
            return RecoveryAction(
                action="abort",
                reason=f"Max retries exceeded for {analysis.task_id}",
            )
        
        action = strategy.get("action", "retry")
        
        if action == "retry_modified":
            return RecoveryAction(
                action="retry_modified",
                modified_task=self._modify_task(analysis),
                reason=analysis.suggested_fix,
            )
        elif action == "redelegate":
            return RecoveryAction(
                action="redelegate",
                new_role=analysis.suggested_role,
                reason=analysis.suggested_fix,
            )
        else:
            return RecoveryAction(
                action="retry",
                reason=analysis.suggested_fix,
            )
    
    async def generate_alternative(
        self,
        node: TaskNode,
        analysis: FailureAnalysis,
    ) -> Optional[str]:
        """Generate an alternative approach using LLM."""
        if not self.backend:
            return None
        
        prompt = f"""A task failed. Generate an alternative approach.

Original task: {node.description}
Assigned role: {node.assigned_role}
Error: {analysis.error}
Error type: {analysis.error_type}

Provide a modified task description that approaches the goal differently.
Output only the new task description, nothing else."""

        try:
            chunks = []
            async for chunk in self.backend.respond(
                system_prompt="You are a planning assistant. Generate alternative task approaches.",
                messages=[{"role": "user", "content": prompt}],
                tools=[],
                tool_executor=None,
                memory=None,
                brain_context=None,
            ):
                chunks.append(chunk)
            return "".join(chunks).strip()
        except Exception:
            return None
    
    def _classify_error(self, error: str) -> str:
        """Classify error type from error message."""
        error_lower = error.lower()
        for error_type, patterns in self.ERROR_PATTERNS.items():
            for pattern in patterns:
                if re.search(pattern, error_lower):
                    return error_type
        return "unknown"
    
    def _extract_root_cause(self, error: str) -> str:
        """Extract the root cause from error message."""
        # Simple extraction: first sentence or first 200 chars
        sentences = re.split(r'[.!?\n]', error)
        if sentences:
            return sentences[0][:200]
        return error[:200]
    
    def _suggest_role(self, node: TaskNode, error_type: str) -> Optional[str]:
        """Suggest an alternative role for the task."""
        if error_type == "resource" and node.assigned_role != "system":
            return "system"
        if error_type == "network" and node.assigned_role != "researcher":
            return "researcher"
        return None
    
    def _modify_task(self, analysis: FailureAnalysis) -> str:
        """Generate a modified task description."""
        # Add error context to help guide retry
        return f"Retry with fix: {analysis.suggested_fix}. Original error: {analysis.root_cause}"
    
    def get_failure_stats(self) -> dict[str, Any]:
        """Get statistics on failures."""
        if not self.failure_history:
            return {"total_failures": 0}
        
        by_type: dict[str, int] = {}
        for f in self.failure_history:
            by_type[f.error_type] = by_type.get(f.error_type, 0) + 1
        
        recoverable = sum(1 for f in self.failure_history if f.is_recoverable)
        
        return {
            "total_failures": len(self.failure_history),
            "by_type": by_type,
            "recoverable_count": recoverable,
            "unrecoverable_count": len(self.failure_history) - recoverable,
        }
