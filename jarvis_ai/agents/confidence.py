"""Confidence scoring for output quality assessment.

This module provides confidence scoring based on multiple factors
including data quality, reasoning steps, and historical accuracy.

Requirements: 25.1-25.7
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional


@dataclass
class ConfidenceBreakdown:
    """Breakdown of confidence score by factor.

    Requirements: 25.5

    Attributes:
        data_quality: Quality of input data (0.0-1.0).
        reasoning_steps: Quality of reasoning (0.0-1.0).
        historical_accuracy: Agent's historical accuracy (0.0-1.0).
        tool_reliability: Reliability of tools used (0.0-1.0).
        context_completeness: Completeness of context (0.0-1.0).
    """

    data_quality: float = 0.5
    reasoning_steps: float = 0.5
    historical_accuracy: float = 0.5
    tool_reliability: float = 0.5
    context_completeness: float = 0.5

    def to_dict(self) -> dict[str, float]:
        """Convert to dictionary representation."""
        return {
            "data_quality": self.data_quality,
            "reasoning_steps": self.reasoning_steps,
            "historical_accuracy": self.historical_accuracy,
            "tool_reliability": self.tool_reliability,
            "context_completeness": self.context_completeness,
        }

    @classmethod
    def from_dict(cls, data: dict[str, float]) -> "ConfidenceBreakdown":
        """Create from dictionary representation."""
        return cls(
            data_quality=data.get("data_quality", 0.5),
            reasoning_steps=data.get("reasoning_steps", 0.5),
            historical_accuracy=data.get("historical_accuracy", 0.5),
            tool_reliability=data.get("tool_reliability", 0.5),
            context_completeness=data.get("context_completeness", 0.5),
        )


@dataclass
class ConfidenceResult:
    """Result of confidence scoring.

    Requirements: 25.1, 25.3

    Attributes:
        score: Raw confidence score (0.0-1.0).
        percentage: Score as percentage (0-100).
        interpretation: Human-readable interpretation.
        breakdown: Factor breakdown.
        needs_review: Whether output needs human review.
        calibration_adjusted: Whether score was calibrated.
        timestamp: When confidence was calculated.
    """

    score: float
    percentage: float = 0.0
    interpretation: str = ""
    breakdown: Optional[ConfidenceBreakdown] = None
    needs_review: bool = False
    calibration_adjusted: bool = False
    timestamp: datetime = field(default_factory=datetime.now)

    def __post_init__(self) -> None:
        """Calculate derived fields."""
        self.percentage = self.score * 100

        if self.score >= 0.9:
            self.interpretation = "Very high confidence"
        elif self.score >= 0.75:
            self.interpretation = "High confidence"
        elif self.score >= 0.6:
            self.interpretation = "Moderate confidence"
        elif self.score >= 0.4:
            self.interpretation = "Low confidence"
        else:
            self.interpretation = "Very low confidence"

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary representation."""
        return {
            "score": self.score,
            "percentage": self.percentage,
            "interpretation": self.interpretation,
            "breakdown": self.breakdown.to_dict() if self.breakdown else None,
            "needs_review": self.needs_review,
            "calibration_adjusted": self.calibration_adjusted,
            "timestamp": self.timestamp.isoformat(),
        }


@dataclass
class ConfidenceScorer:
    """Calculates confidence scores for agent outputs.

    Evaluates multiple factors including data quality, reasoning
    steps, historical accuracy, tool reliability, and context
    completeness to produce a comprehensive confidence score.

    Requirements: 25.1-25.7

    Attributes:
        review_threshold: Threshold for flagging outputs for review.
        historical_accuracy: Historical accuracy by agent_id.
        tool_reliability: Reliability scores by tool_name.
        calibration_data: Calibration data for score adjustment.
    """

    review_threshold: float = 0.6
    historical_accuracy: dict[str, float] = field(default_factory=dict)
    tool_reliability: dict[str, float] = field(default_factory=dict)
    calibration_data: dict[str, Any] = field(default_factory=dict)
    _calibration_enabled: bool = True

    def calculate(
        self,
        agent_id: str,
        output: Any,
        data_quality: float = 0.5,
        reasoning_quality: float = 0.5,
        context_completeness: float = 0.5,
        tools_used: Optional[list[str]] = None,
    ) -> ConfidenceResult:
        """Calculate confidence score considering multiple factors.

        Requirements: 25.1, 25.2

        Args:
            agent_id: ID of the agent producing output.
            output: The output to score.
            data_quality: Quality of input data (0.0-1.0).
            reasoning_quality: Quality of reasoning (0.0-1.0).
            context_completeness: Completeness of context (0.0-1.0).
            tools_used: List of tools used.

        Returns:
            ConfidenceResult with score and breakdown.
        """
        # Get historical accuracy for agent
        hist_accuracy = self.get_historical_accuracy(agent_id)

        # Calculate tool reliability
        tool_rel = self._calculate_tool_reliability(tools_used or [])

        # Create breakdown
        breakdown = ConfidenceBreakdown(
            data_quality=data_quality,
            reasoning_steps=reasoning_quality,
            historical_accuracy=hist_accuracy,
            tool_reliability=tool_rel,
            context_completeness=context_completeness,
        )

        # Calculate weighted score
        weights = {
            "data_quality": 0.2,
            "reasoning_steps": 0.25,
            "historical_accuracy": 0.25,
            "tool_reliability": 0.15,
            "context_completeness": 0.15,
        }

        score = (
            weights["data_quality"] * breakdown.data_quality
            + weights["reasoning_steps"] * breakdown.reasoning_steps
            + weights["historical_accuracy"] * breakdown.historical_accuracy
            + weights["tool_reliability"] * breakdown.tool_reliability
            + weights["context_completeness"] * breakdown.context_completeness
        )

        # Apply calibration if enabled
        calibration_adjusted = False
        if self._calibration_enabled and agent_id in self.calibration_data:
            score, calibration_adjusted = self.calibrate(agent_id, score)

        # Check if needs review
        needs_review = self.flag_for_review(score)

        return ConfidenceResult(
            score=score,
            breakdown=breakdown,
            needs_review=needs_review,
            calibration_adjusted=calibration_adjusted,
        )

    def assess_data_quality(
        self,
        data: Any,
        source: Optional[str] = None,
    ) -> float:
        """Assess the quality of input data.

        Requirements: 25.2

        Args:
            data: The data to assess.
            source: Optional source identifier.

        Returns:
            Data quality score (0.0-1.0).
        """
        if data is None:
            return 0.0

        score = 0.5  # Base score

        # Check data type
        if isinstance(data, (dict, list)):
            if isinstance(data, dict):
                if data:
                    # Check for expected keys
                    score = min(1.0, score + 0.1 * len(data))
                else:
                    score = 0.2  # Empty dict
            elif isinstance(data, list):
                if data:
                    # Check list completeness
                    score = min(1.0, score + 0.05 * len(data))
                else:
                    score = 0.2  # Empty list
        elif isinstance(data, str):
            if len(data) > 100:
                score = 0.8
            elif len(data) > 10:
                score = 0.6
            else:
                score = 0.3

        # Adjust for known sources
        if source:
            source_scores = {
                "api": 0.9,
                "database": 0.85,
                "user_input": 0.7,
                "web": 0.6,
                "unknown": 0.5,
            }
            score = min(1.0, score * source_scores.get(source, 0.5))

        return score

    def get_historical_accuracy(self, agent_id: str) -> float:
        """Retrieve historical accuracy for an agent.

        Requirements: 25.2

        Args:
            agent_id: ID of the agent.

        Returns:
            Historical accuracy score (0.0-1.0).
        """
        return self.historical_accuracy.get(agent_id, 0.5)

    def update_historical_accuracy(
        self,
        agent_id: str,
        was_correct: bool,
    ) -> None:
        """Update historical accuracy for an agent.

        Args:
            agent_id: ID of the agent.
            was_correct: Whether the agent's output was correct.
        """
        current = self.historical_accuracy.get(agent_id, 0.5)
        # Exponential moving average
        alpha = 0.1
        new_value = 1.0 if was_correct else 0.0
        self.historical_accuracy[agent_id] = alpha * new_value + (1 - alpha) * current

    def flag_for_review(self, confidence_score: float) -> bool:
        """Flag outputs with confidence below threshold.

        Requirements: 25.4

        Args:
            confidence_score: The confidence score.

        Returns:
            True if below threshold, False otherwise.
        """
        return confidence_score < self.review_threshold

    def apply_conservative_default(
        self,
        agent_id: str,
        calculation_error: Optional[str] = None,
    ) -> ConfidenceResult:
        """Apply conservative default scoring when calculation fails.

        Uses real scores even when very low.

        Requirements: 25.6

        Args:
            agent_id: ID of the agent.
            calculation_error: Optional error message.

        Returns:
            Conservative ConfidenceResult.
        """
        # Use historical accuracy if available, otherwise 0.3
        base_score = self.historical_accuracy.get(agent_id, 0.3)

        # Apply conservative adjustment
        conservative_score = base_score * 0.7  # Reduce by 30%

        return ConfidenceResult(
            score=conservative_score,
            breakdown=ConfidenceBreakdown(
                data_quality=0.3,
                reasoning_steps=0.3,
                historical_accuracy=base_score,
                tool_reliability=0.3,
                context_completeness=0.3,
            ),
            needs_review=True,
        )

    def calibrate(
        self,
        agent_id: str,
        raw_score: float,
    ) -> tuple[float, bool]:
        """Calibrate score based on outcome feedback.

        Requirements: 25.7

        Args:
            agent_id: ID of the agent.
            raw_score: The raw confidence score.

        Returns:
            Tuple of (calibrated_score, was_adjusted).
        """
        if agent_id not in self.calibration_data:
            return raw_score, False

        calibration = self.calibration_data[agent_id]

        # Apply calibration transformation
        # If agent tends to be overconfident, reduce score
        # If underconfident, increase score
        bias = calibration.get("bias", 0.0)
        scale = calibration.get("scale", 1.0)

        calibrated = (raw_score - bias) * scale
        calibrated = max(0.0, min(1.0, calibrated))

        return calibrated, abs(calibrated - raw_score) > 0.01

    def update_calibration(
        self,
        agent_id: str,
        predicted_confidence: float,
        actual_outcome: bool,
    ) -> None:
        """Update calibration data based on outcomes.

        Args:
            agent_id: ID of the agent.
            predicted_confidence: The predicted confidence score.
            actual_outcome: The actual outcome (True if correct).
        """
        if agent_id not in self.calibration_data:
            self.calibration_data[agent_id] = {
                "samples": 0,
                "total_error": 0.0,
                "bias": 0.0,
                "scale": 1.0,
            }

        cal = self.calibration_data[agent_id]
        cal["samples"] += 1

        # Calculate error
        actual = 1.0 if actual_outcome else 0.0
        error = predicted_confidence - actual
        cal["total_error"] += error

        # Update bias (average error)
        cal["bias"] = cal["total_error"] / cal["samples"]

        # Update scale (would need more sophisticated analysis)
        # For now, keep scale at 1.0

    def _calculate_tool_reliability(self, tools: list[str]) -> float:
        """Calculate aggregate tool reliability.

        Args:
            tools: List of tool names.

        Returns:
            Aggregate reliability score (0.0-1.0).
        """
        if not tools:
            return 0.5

        reliabilities = [
            self.tool_reliability.get(tool, 0.7)  # Default to 0.7
            for tool in tools
        ]

        # Average reliability
        return sum(reliabilities) / len(reliabilities)

    def set_tool_reliability(
        self,
        tool_name: str,
        reliability: float,
    ) -> None:
        """Set reliability score for a tool.

        Args:
            tool_name: Name of the tool.
            reliability: Reliability score (0.0-1.0).
        """
        self.tool_reliability[tool_name] = max(0.0, min(1.0, reliability))

    def get_stats(self) -> dict[str, Any]:
        """Get scorer statistics.

        Returns:
            Dictionary with current state statistics.
        """
        return {
            "review_threshold": self.review_threshold,
            "agents_tracked": len(self.historical_accuracy),
            "tools_tracked": len(self.tool_reliability),
            "calibration_enabled": self._calibration_enabled,
            "agents_with_calibration": len(self.calibration_data),
        }
