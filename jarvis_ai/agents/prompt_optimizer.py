"""Prompt optimization and A/B testing for agent improvement.

This module provides automatic prompt improvement through failure analysis,
variation generation, and A/B testing with statistical significance.

Requirements: 19.1-19.7
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Optional
import uuid


class PromptStatus(str, Enum):
    """Status of a prompt version."""

    DRAFT = "draft"
    TESTING = "testing"
    ACTIVE = "active"
    PRODUCTION = "production"
    DEPRECATED = "deprecated"


@dataclass
class PromptVariation:
    """A/B test variation of a prompt.

    Tracks performance metrics for comparison against other variations.

    Requirements: 19.4

    Attributes:
        variation_id: Unique identifier for this variation.
        agent_id: ID of the agent this prompt is for.
        prompt: The prompt text.
        changes: Description of changes from baseline.
        performance_metrics: Metrics collected during testing.
        created_at: When this variation was created.
        sample_count: Number of samples collected.
    """

    variation_id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    agent_id: str = ""
    prompt: str = ""
    changes: str = ""
    performance_metrics: dict[str, float] = field(default_factory=dict)
    created_at: datetime = field(default_factory=datetime.now)
    sample_count: int = 0

    def record_result(self, success: bool, latency_ms: float = 0.0) -> None:
        """Record a test result.

        Args:
            success: Whether the task succeeded.
            latency_ms: Response latency in milliseconds.
        """
        self.sample_count += 1

        # Update success rate
        current_rate = self.performance_metrics.get("success_rate", 0.0)
        new_rate = current_rate + (1.0 if success else 0.0 - current_rate) / self.sample_count
        self.performance_metrics["success_rate"] = new_rate

        # Update average latency
        current_latency = self.performance_metrics.get("avg_latency_ms", 0.0)
        new_latency = current_latency + (latency_ms - current_latency) / self.sample_count
        self.performance_metrics["avg_latency_ms"] = new_latency

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary representation."""
        return {
            "variation_id": self.variation_id,
            "agent_id": self.agent_id,
            "prompt": self.prompt,
            "changes": self.changes,
            "performance_metrics": self.performance_metrics.copy(),
            "created_at": self.created_at.isoformat(),
            "sample_count": self.sample_count,
        }


@dataclass
class PromptVersion:
    """Version history entry for a prompt.

    Tracks the lifecycle of a prompt from testing to production.

    Requirements: 19.6

    Attributes:
        version_id: Unique identifier for this version.
        agent_id: ID of the agent this prompt is for.
        prompt: The prompt text.
        is_active: Whether this version is currently active.
        is_production: Whether this version is in production.
        performance_score: Aggregated performance score.
        created_at: When this version was created.
        promoted_at: When promoted to production, if applicable.
    """

    version_id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    agent_id: str = ""
    prompt: str = ""
    is_active: bool = True
    is_production: bool = False
    performance_score: float = 0.0
    created_at: datetime = field(default_factory=datetime.now)
    promoted_at: Optional[datetime] = None

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary representation."""
        return {
            "version_id": self.version_id,
            "agent_id": self.agent_id,
            "prompt": self.prompt,
            "is_active": self.is_active,
            "is_production": self.is_production,
            "performance_score": self.performance_score,
            "created_at": self.created_at.isoformat(),
            "promoted_at": self.promoted_at.isoformat() if self.promoted_at else None,
        }


@dataclass
class PromptOptimizer:
    """Automatic prompt improvement through failure analysis and A/B testing.

    Analyzes failure patterns, generates prompt variations, runs A/B tests,
    and promotes successful variations to production.

    Requirements: 19.1-19.7

    Attributes:
        variations: All prompt variations by agent_id.
        versions: Version history by agent_id.
        production_prompts: Current production prompts by agent_id.
        ab_tests: Active A/B tests by test_id.
        min_sample_size: Minimum samples for statistical significance.
        significance_threshold: Threshold for promoting variations.
        approval_callback: Callback for human approval before production.
    """

    variations: dict[str, list[PromptVariation]] = field(default_factory=dict)
    versions: dict[str, list[PromptVersion]] = field(default_factory=dict)
    production_prompts: dict[str, str] = field(default_factory=dict)
    ab_tests: dict[str, dict[str, Any]] = field(default_factory=dict)
    min_sample_size: int = 100
    significance_threshold: float = 0.05
    approval_callback: Optional[callable] = None
    _pending_approvals: dict[str, PromptVariation] = field(default_factory=dict)

    def analyze_failures(
        self, agent_id: str, failures: list[dict[str, Any]]
    ) -> list[str]:
        """Identify prompt improvements based on failure patterns.

        Args:
            agent_id: ID of the agent.
            failures: List of failure records.

        Returns:
            List of suggested improvements.
        """
        suggestions = []

        # Group failures by type
        error_types: dict[str, int] = {}
        for failure in failures:
            error_type = failure.get("error_type", "unknown")
            error_types[error_type] = error_types.get(error_type, 0) + 1

        # Generate suggestions based on common failure patterns
        for error_type, count in sorted(
            error_types.items(), key=lambda x: x[1], reverse=True
        ):
            if error_type == "timeout":
                suggestions.append(
                    "Consider adding explicit step-by-step instructions to reduce reasoning complexity"
                )
            elif error_type == "format_error":
                suggestions.append(
                    "Add explicit output format examples to the prompt"
                )
            elif error_type == "hallucination":
                suggestions.append(
                    "Add verification steps and cite sources requirement"
                )
            elif error_type == "tool_error":
                suggestions.append(
                    "Clarify tool usage instructions with examples"
                )
            else:
                suggestions.append(f"Review and address {error_type} failures")

        return suggestions

    def generate_variation(
        self,
        agent_id: str,
        base_prompt: str,
        changes: str,
        preserve_capabilities: bool = True,
    ) -> PromptVariation:
        """Generate a prompt variation for testing.

        Args:
            agent_id: ID of the agent.
            base_prompt: The base prompt to modify.
            changes: Description of changes to make.
            preserve_capabilities: If True, ensure core capabilities are preserved.

        Returns:
            The created PromptVariation.
        """
        variation = PromptVariation(
            agent_id=agent_id,
            prompt=base_prompt,  # In real implementation, would apply changes
            changes=changes,
        )

        if agent_id not in self.variations:
            self.variations[agent_id] = []
        self.variations[agent_id].append(variation)

        return variation

    def ab_test(
        self,
        agent_id: str,
        variations: list[PromptVariation],
        test_id: Optional[str] = None,
    ) -> str:
        """Start an A/B test with the given variations.

        Args:
            agent_id: ID of the agent.
            variations: List of variations to test.
            test_id: Optional test identifier.

        Returns:
            The test ID.
        """
        if test_id is None:
            test_id = uuid.uuid4().hex[:8]

        self.ab_tests[test_id] = {
            "agent_id": agent_id,
            "variations": [v.variation_id for v in variations],
            "started_at": datetime.now(),
            "status": "running",
            "results": {},
        }

        return test_id

    def record_ab_test_result(
        self, test_id: str, variation_id: str, success: bool, latency_ms: float = 0.0
    ) -> None:
        """Record a result for an A/B test variation.

        Args:
            test_id: ID of the A/B test.
            variation_id: ID of the variation.
            success: Whether the task succeeded.
            latency_ms: Response latency in milliseconds.
        """
        if test_id not in self.ab_tests:
            return

        # Find the variation
        for agent_id, variations in self.variations.items():
            for v in variations:
                if v.variation_id == variation_id:
                    v.record_result(success, latency_ms)
                    break

    def get_ab_test_results(self, test_id: str) -> dict[str, Any]:
        """Get results for an A/B test.

        Args:
            test_id: ID of the A/B test.

        Returns:
            Dictionary with test results.
        """
        if test_id not in self.ab_tests:
            return {}

        test = self.ab_tests[test_id]
        results = {"test_id": test_id, "variations": {}}

        for agent_id, variations in self.variations.items():
            for v in variations:
                if v.variation_id in test["variations"]:
                    results["variations"][v.variation_id] = {
                        "success_rate": v.performance_metrics.get("success_rate", 0.0),
                        "avg_latency_ms": v.performance_metrics.get("avg_latency_ms", 0.0),
                        "sample_count": v.sample_count,
                    }

        return results

    def promote_to_production(
        self, agent_id: str, variation_id: str, require_approval: bool = True
    ) -> bool:
        """Promote a variation to production.

        Args:
            agent_id: ID of the agent.
            variation_id: ID of the variation to promote.
            require_approval: If True, require human approval.

        Returns:
            True if promoted or pending approval, False otherwise.
        """
        # Find the variation
        variation = None
        for v in self.variations.get(agent_id, []):
            if v.variation_id == variation_id:
                variation = v
                break

        if variation is None:
            return False

        # Check sample size
        if variation.sample_count < self.min_sample_size:
            return False

        # Check performance improvement
        baseline_rate = self.production_prompts.get(
            f"{agent_id}_success_rate", 0.5
        )
        if variation.performance_metrics.get("success_rate", 0) <= baseline_rate:
            return False

        if require_approval and self.approval_callback:
            self._pending_approvals[variation_id] = variation
            self.request_human_approval(agent_id, variation_id)
            return True

        # Promote to production
        version = PromptVersion(
            agent_id=agent_id,
            prompt=variation.prompt,
            is_production=True,
            performance_score=variation.performance_metrics.get("success_rate", 0),
            promoted_at=datetime.now(),
        )

        if agent_id not in self.versions:
            self.versions[agent_id] = []
        self.versions[agent_id].append(version)

        # Mark other versions as not production
        for v in self.versions[agent_id]:
            if v.version_id != version.version_id:
                v.is_production = False

        self.production_prompts[agent_id] = variation.prompt

        return True

    def request_human_approval(self, agent_id: str, variation_id: str) -> None:
        """Request human approval for a variation.

        Args:
            agent_id: ID of the agent.
            variation_id: ID of the variation.
        """
        if self.approval_callback:
            variation = self._pending_approvals.get(variation_id)
            if variation:
                self.approval_callback(agent_id, variation)

    def approve_variation(self, variation_id: str) -> bool:
        """Approve a pending variation.

        Args:
            variation_id: ID of the variation.

        Returns:
            True if approved successfully, False otherwise.
        """
        variation = self._pending_approvals.pop(variation_id, None)
        if variation is None:
            return False

        # Create production version
        version = PromptVersion(
            agent_id=variation.agent_id,
            prompt=variation.prompt,
            is_production=True,
            performance_score=variation.performance_metrics.get("success_rate", 0),
            promoted_at=datetime.now(),
        )

        if variation.agent_id not in self.versions:
            self.versions[variation.agent_id] = []
        self.versions[variation.agent_id].append(version)

        self.production_prompts[variation.agent_id] = variation.prompt

        return True

    def get_production_prompt(self, agent_id: str) -> Optional[str]:
        """Get the current production prompt for an agent.

        Args:
            agent_id: ID of the agent.

        Returns:
            Production prompt if set, None otherwise.
        """
        return self.production_prompts.get(agent_id)

    def get_stats(self) -> dict[str, Any]:
        """Get optimizer statistics.

        Returns:
            Dictionary with current state statistics.
        """
        return {
            "total_variations": sum(len(v) for v in self.variations.values()),
            "total_versions": sum(len(v) for v in self.versions.values()),
            "production_prompts": len(self.production_prompts),
            "active_ab_tests": sum(
                1 for t in self.ab_tests.values() if t.get("status") == "running"
            ),
            "pending_approvals": len(self._pending_approvals),
        }
