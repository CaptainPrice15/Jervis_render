"""Cross-agent verification for critical output validation.

This module provides multi-agent verification of outputs for
critical operations, including vote aggregation and disagreement
resolution.

Requirements: 24.1-24.7
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional
import uuid


@dataclass
class VerificationVote:
    """A verifier's vote on an output.

    Requirements: 24.1

    Attributes:
        verifier_id: ID of the verifying agent.
        agrees: Whether the verifier agrees with the output.
        confidence: Confidence in the vote (0.0-1.0).
        notes: Additional notes from the verifier.
        timestamp: When the vote was cast.
    """

    verifier_id: str
    agrees: bool
    confidence: float = 0.5
    notes: str = ""
    timestamp: datetime = field(default_factory=datetime.now)
    vote_id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary representation."""
        return {
            "vote_id": self.vote_id,
            "verifier_id": self.verifier_id,
            "agrees": self.agrees,
            "confidence": self.confidence,
            "notes": self.notes,
            "timestamp": self.timestamp.isoformat(),
        }


@dataclass
class VerificationResult:
    """Result of cross-agent verification.

    Requirements: 24.4

    Attributes:
        output_id: ID of the verified output.
        verification_passed: Whether verification succeeded.
        votes: All votes cast.
        aggregate_confidence: Aggregated confidence score.
        needs_human_review: Whether human review is required.
        timestamp: When verification completed.
    """

    output_id: str
    verification_passed: bool
    votes: list[VerificationVote] = field(default_factory=list)
    aggregate_confidence: float = 0.0
    needs_human_review: bool = False
    timestamp: datetime = field(default_factory=datetime.now)
    result_id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary representation."""
        return {
            "result_id": self.result_id,
            "output_id": self.output_id,
            "verification_passed": self.verification_passed,
            "votes": [v.to_dict() for v in self.votes],
            "aggregate_confidence": self.aggregate_confidence,
            "needs_human_review": self.needs_human_review,
            "timestamp": self.timestamp.isoformat(),
        }


@dataclass
class CrossAgentVerifier:
    """Verifies critical outputs through multiple agents.

    Selects appropriate verifiers, aggregates votes, resolves
    disagreements, and flags outputs for human review.

    Requirements: 24.1-24.7

    Attributes:
        results: Verification results by output_id.
        verifier_pools: Available verifiers by task type.
        human_review_threshold: Confidence threshold for human review.
        accuracy_tracking: Accuracy tracking by verifier_id.
        audit_trail: Complete audit trail of verifications.
    """

    results: dict[str, VerificationResult] = field(default_factory=dict)
    verifier_pools: dict[str, list[str]] = field(default_factory=dict)
    human_review_threshold: float = 0.7
    accuracy_tracking: dict[str, dict[str, Any]] = field(default_factory=dict)
    audit_trail: list[dict[str, Any]] = field(default_factory=list)
    _min_verifiers: int = 2
    _max_verifiers: int = 5

    def register_verifier(self, task_type: str, verifier_id: str) -> None:
        """Register a verifier for a task type.

        Args:
            task_type: Type of task this verifier can verify.
            verifier_id: ID of the verifier agent.
        """
        if task_type not in self.verifier_pools:
            self.verifier_pools[task_type] = []

        if verifier_id not in self.verifier_pools[task_type]:
            self.verifier_pools[task_type].append(verifier_id)

    def select_verifiers(
        self,
        task_type: str,
        output_agent_id: str,
        count: Optional[int] = None,
    ) -> list[str]:
        """Select appropriate verifiers for a task.

        Args:
            task_type: Type of task.
            output_agent_id: ID of agent that produced output.
            count: Number of verifiers to select.

        Returns:
            List of verifier agent IDs.
        """
        if task_type not in self.verifier_pools:
            return []

        available = [
            v for v in self.verifier_pools[task_type]
            if v != output_agent_id
        ]

        if not available:
            return []

        if count is None:
            count = min(self._min_verifiers, len(available))

        count = min(count, self._max_verifiers, len(available))

        # Select verifiers with highest accuracy
        sorted_verifiers = sorted(
            available,
            key=lambda v: self.accuracy_tracking.get(v, {}).get("accuracy", 0.5),
            reverse=True,
        )

        return sorted_verifiers[:count]

    def verify(
        self,
        output_id: str,
        output: Any,
        task_type: str,
        output_agent_id: str,
        votes: Optional[list[VerificationVote]] = None,
    ) -> VerificationResult:
        """Verify an output through multiple agents.

        Does not send output for verification when no verifiers available.

        Args:
            output_id: ID of the output.
            output: The output to verify.
            task_type: Type of task.
            output_agent_id: ID of agent that produced output.
            votes: Optional pre-collected votes.

        Returns:
            VerificationResult with verification outcome.
        """
        verifiers = self.select_verifiers(task_type, output_agent_id)

        if not verifiers:
            # No verifiers available - skip verification
            result = VerificationResult(
                output_id=output_id,
                verification_passed=True,
                votes=[],
                aggregate_confidence=1.0,
                needs_human_review=False,
            )
            self.results[output_id] = result
            return result

        # Use provided votes or empty list
        vote_list = votes or []

        # Aggregate confidence
        aggregate_conf = self.aggregate_confidence(vote_list)

        # Determine if passed
        if vote_list:
            agrees_count = sum(1 for v in vote_list if v.agrees)
            agrees_ratio = agrees_count / len(vote_list)
            passed = agrees_ratio >= 0.5
        else:
            passed = True
            agrees_ratio = 1.0

        # Check if needs human review
        needs_review = aggregate_conf < self.human_review_threshold

        result = VerificationResult(
            output_id=output_id,
            verification_passed=passed,
            votes=vote_list,
            aggregate_confidence=aggregate_conf,
            needs_human_review=needs_review,
        )

        self.results[output_id] = result

        # Add to audit trail
        self._add_audit_entry(output_id, task_type, result)

        return result

    def resolve_disagreement(
        self,
        output_id: str,
        votes: list[VerificationVote],
    ) -> VerificationVote:
        """Resolve disagreement between verifiers.

        Initiates resolution process when verifiers disagree.

        Args:
            output_id: ID of the output.
            votes: The disagreeing votes.

        Returns:
            A resolution vote.
        """
        if not votes:
            raise ValueError("No votes to resolve")

        # Group by agrees
        agrees = [v for v in votes if v.agrees]
        disagrees = [v for v in votes if not v.agrees]

        # Weight by confidence and historical accuracy
        agrees_weight = sum(
            v.confidence * self.accuracy_tracking.get(v.verifier_id, {}).get("accuracy", 0.5)
            for v in agrees
        )
        disagrees_weight = sum(
            v.confidence * self.accuracy_tracking.get(v.verifier_id, {}).get("accuracy", 0.5)
            for v in disagrees
        )

        # Create resolution vote
        resolution = VerificationVote(
            verifier_id="resolution",
            agrees=agrees_weight >= disagrees_weight,
            confidence=abs(agrees_weight - disagrees_weight) / (agrees_weight + disagrees_weight + 0.001),
            notes=f"Resolved disagreement: {len(agrees)} agrees vs {len(disagrees)} disagrees",
        )

        return resolution

    def aggregate_confidence(self, votes: list[VerificationVote]) -> float:
        """Aggregate verification results with confidence scores.

        Args:
            votes: List of verification votes.

        Returns:
            Aggregated confidence score (0.0-1.0).
        """
        if not votes:
            return 1.0

        # Weight by verifier accuracy
        total_weight = 0.0
        weighted_confidence = 0.0

        for vote in votes:
            accuracy = self.accuracy_tracking.get(vote.verifier_id, {}).get("accuracy", 0.5)
            weight = vote.confidence * accuracy

            if vote.agrees:
                weighted_confidence += weight
            else:
                weighted_confidence += weight * 0.3  # Disagreement reduces confidence

            total_weight += weight

        if total_weight == 0:
            return 0.5

        return min(1.0, weighted_confidence / total_weight)

    def flag_for_review(
        self,
        output_id: str,
        reason: str = "",
    ) -> None:
        """Flag an output for human review.

        Args:
            output_id: ID of the output.
            reason: Reason for flagging.
        """
        if output_id in self.results:
            self.results[output_id].needs_human_review = True

        self._add_audit_entry(
            output_id,
            "review_flagged",
            {"reason": reason},
        )

    def track_accuracy(
        self,
        verifier_id: str,
        was_correct: bool,
    ) -> None:
        """Track verification accuracy over time.

        Args:
            verifier_id: ID of the verifier.
            was_correct: Whether the verifier's vote was correct.
        """
        if verifier_id not in self.accuracy_tracking:
            self.accuracy_tracking[verifier_id] = {
                "total": 0,
                "correct": 0,
                "accuracy": 0.5,
            }

        tracking = self.accuracy_tracking[verifier_id]
        tracking["total"] += 1
        if was_correct:
            tracking["correct"] += 1
        tracking["accuracy"] = tracking["correct"] / tracking["total"]

    def get_audit_trail(
        self,
        output_id: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        """Get audit trail for all or specific verifications.

        Args:
            output_id: Optional output ID to filter by.

        Returns:
            List of audit entries.
        """
        if output_id is None:
            return list(self.audit_trail)

        return [e for e in self.audit_trail if e.get("output_id") == output_id]

    def _add_audit_entry(
        self,
        output_id: str,
        action: str,
        details: dict[str, Any],
    ) -> None:
        """Add an entry to the audit trail.

        Args:
            output_id: ID of the output.
            action: Action performed.
            details: Additional details.
        """
        entry = {
            "output_id": output_id,
            "action": action,
            "details": details,
            "timestamp": datetime.now().isoformat(),
        }
        self.audit_trail.append(entry)

    def get_stats(self) -> dict[str, Any]:
        """Get verifier statistics.

        Returns:
            Dictionary with current state statistics.
        """
        return {
            "total_verifications": len(self.results),
            "verifier_pools": {
                k: len(v) for k, v in self.verifier_pools.items()
            },
            "verifications_passed": sum(
                1 for r in self.results.values() if r.verification_passed
            ),
            "verifications_flagged": sum(
                1 for r in self.results.values() if r.needs_human_review
            ),
            "audit_trail_entries": len(self.audit_trail),
        }
