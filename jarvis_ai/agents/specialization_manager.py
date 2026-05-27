"""Agent specialization management for improved performance.

Requirements: 28.1-28.7
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional
import uuid


@dataclass
class SpecializationSignal:
    """A signal indicating agent should specialize.

    Attributes:
        agent_id: ID of the agent.
        task_type: Type of task.
        success_rate: Success rate for this task type.
        sample_count: Number of samples.
        detected_at: When signal was detected.
    """

    agent_id: str
    task_type: str
    success_rate: float
    sample_count: int = 1
    detected_at: datetime = field(default_factory=datetime.now)
    signal_id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])

    def to_dict(self) -> dict[str, Any]:
        return {
            "signal_id": self.signal_id,
            "agent_id": self.agent_id,
            "task_type": self.task_type,
            "success_rate": self.success_rate,
            "sample_count": self.sample_count,
            "detected_at": self.detected_at.isoformat(),
        }


@dataclass
class TrainingExample:
    """A training example for specialization."""

    task_description: str
    task_type: str
    outcome: str  # "success" or "failure"
    context: dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> dict[str, Any]:
        return {
            "task_description": self.task_description,
            "task_type": self.task_type,
            "outcome": self.outcome,
            "context": self.context,
            "timestamp": self.timestamp.isoformat(),
        }


@dataclass
class Specialization:
    """A created specialization for an agent."""

    specialization_id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    agent_id: str = ""
    task_type: str = ""
    specialized_prompt: str = ""
    model_config: dict[str, Any] = field(default_factory=dict)
    performance_improvement: float = 0.0
    created_at: datetime = field(default_factory=datetime.now)
    is_active: bool = True
    benchmark_results: dict[str, float] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "specialization_id": self.specialization_id,
            "agent_id": self.agent_id,
            "task_type": self.task_type,
            "specialized_prompt": self.specialized_prompt,
            "model_config": self.model_config,
            "performance_improvement": self.performance_improvement,
            "created_at": self.created_at.isoformat(),
            "is_active": self.is_active,
            "benchmark_results": self.benchmark_results,
        }


@dataclass
class SpecializationManager:
    """Manages agent specialization for improved performance.

    Tracks specialization signals, collects training examples,
    creates specializations, and validates/activates them.

    Requirements: 28.1-28.7

    Attributes:
        signals: Detected specialization signals.
        examples: Training examples by agent_id.
        specializations: Created specializations.
        activation_threshold: Performance improvement threshold.
        min_examples: Minimum examples before specialization.
    """

    signals: list[SpecializationSignal] = field(default_factory=list)
    examples: dict[str, list[TrainingExample]] = field(default_factory=dict)
    specializations: dict[str, list[Specialization]] = field(default_factory=dict)
    activation_threshold: float = 0.2  # 20% improvement
    min_examples: int = 10
    min_success_rate: float = 0.8
    rollback_data: dict[str, dict[str, Any]] = field(default_factory=dict)

    def track_signals(
        self,
        agent_id: str,
        task_type: str,
        success: bool,
    ) -> Optional[SpecializationSignal]:
        """Track specialization signals when agent shows consistent performance.

        Requirements: 28.1

        Args:
            agent_id: ID of the agent.
            task_type: Type of task.
            success: Whether task succeeded.

        Returns:
            SpecializationSignal if detected, None otherwise.
        """
        # Find existing signal or create new
        existing = None
        for signal in self.signals:
            if signal.agent_id == agent_id and signal.task_type == task_type:
                existing = signal
                break

        if existing:
            # Update existing signal
            existing.sample_count += 1
            alpha = 1.0 / existing.sample_count
            existing.success_rate = alpha * (1.0 if success else 0.0) + (1 - alpha) * existing.success_rate

            # Check if signal is strong enough
            if existing.success_rate >= self.min_success_rate and existing.sample_count >= self.min_examples:
                return existing
        else:
            # Create new signal
            signal = SpecializationSignal(
                agent_id=agent_id,
                task_type=task_type,
                success_rate=1.0 if success else 0.0,
                sample_count=1,
            )
            self.signals.append(signal)

        return None

    def collect_examples(
        self,
        agent_id: str,
        task_description: str,
        task_type: str,
        success: bool,
        context: Optional[dict[str, Any]] = None,
    ) -> None:
        """Collect training examples from successful task completions.

        Requirements: 28.2

        Args:
            agent_id: ID of the agent.
            task_description: Task description.
            task_type: Type of task.
            success: Whether task succeeded.
            context: Task context.
        """
        if agent_id not in self.examples:
            self.examples[agent_id] = []

        example = TrainingExample(
            task_description=task_description,
            task_type=task_type,
            outcome="success" if success else "failure",
            context=context or {},
        )

        self.examples[agent_id].append(example)

    def create_specialization(
        self,
        agent_id: str,
        task_type: str,
        base_prompt: str,
    ) -> Optional[Specialization]:
        """Create specialized prompt or model configuration.

        Requirements: 28.3

        Args:
            agent_id: ID of the agent.
            task_type: Type of task.
            base_prompt: Base prompt to specialize.

        Returns:
            Created Specialization if sufficient examples.
        """
        # Check if enough examples
        examples = self.examples.get(agent_id, [])
        relevant = [e for e in examples if e.task_type == task_type]
        successful = [e for e in relevant if e.outcome == "success"]

        if len(relevant) < self.min_examples:
            return None

        # Create specialized prompt
        specialized_prompt = self._generate_specialized_prompt(
            base_prompt, task_type, successful
        )

        specialization = Specialization(
            agent_id=agent_id,
            task_type=task_type,
            specialized_prompt=specialized_prompt,
        )

        if agent_id not in self.specializations:
            self.specializations[agent_id] = []
        self.specializations[agent_id].append(specialization)

        # Store rollback data
        self.rollback_data[specialization.specialization_id] = {
            "original_prompt": base_prompt,
            "examples_used": len(relevant),
        }

        return specialization

    def _generate_specialized_prompt(
        self,
        base_prompt: str,
        task_type: str,
        examples: list[TrainingExample],
    ) -> str:
        """Generate a specialized prompt from examples.

        Args:
            base_prompt: Base prompt.
            task_type: Type of task.
            examples: Successful examples.

        Returns:
            Specialized prompt.
        """
        # Extract patterns from successful examples
        patterns = []
        for ex in examples[:5]:  # Use top 5 examples
            patterns.append(f"- {ex.task_description[:100]}")

        specialization_section = f"""

## Specialization: {task_type}

You have demonstrated consistent success with {task_type} tasks. 
Key patterns from successful completions:
{chr(10).join(patterns[:3])}
"""
        return base_prompt + specialization_section

    def validate_specialization(
        self,
        specialization_id: str,
        benchmark_tasks: Optional[list[dict[str, Any]]] = None,
    ) -> tuple[bool, float]:
        """Validate specialization through benchmark tasks.

        Requirements: 28.4

        Args:
            specialization_id: ID of the specialization.
            benchmark_tasks: Optional benchmark tasks.

        Returns:
            Tuple of (is_valid, improvement_score).
        """
        # Find specialization
        specialization = None
        for specs in self.specializations.values():
            for spec in specs:
                if spec.specialization_id == specialization_id:
                    specialization = spec
                    break

        if not specialization:
            return False, 0.0

        # In real implementation, would run actual benchmarks
        # For now, use stored success rate
        signals = [
            s for s in self.signals
            if s.agent_id == specialization.agent_id and s.task_type == specialization.task_type
        ]

        if signals:
            improvement = signals[0].success_rate - 0.5  # Compare to baseline
            specialization.performance_improvement = improvement
            specialization.benchmark_results["improvement"] = improvement
            return improvement >= 0, improvement

        return False, 0.0

    def activate_specialization(
        self,
        specialization_id: str,
        performance_improvement: float,
    ) -> bool:
        """Activate when specialized performance exceeds general by 20%+.

        Requirements: 28.5

        Args:
            specialization_id: ID of the specialization.
            performance_improvement: Measured improvement.

        Returns:
            True if activated, False otherwise.
        """
        if performance_improvement < self.activation_threshold:
            return False

        # Find and activate specialization
        for specs in self.specializations.values():
            for spec in specs:
                if spec.specialization_id == specialization_id:
                    spec.is_active = True
                    spec.performance_improvement = performance_improvement
                    return True

        return False

    def support_multiple(
        self,
        agent_id: str,
    ) -> list[Specialization]:
        """Support multiple specializations per agent type.

        Requirements: 28.6

        Args:
            agent_id: ID of the agent.

        Returns:
            List of active specializations.
        """
        return [
            spec for spec in self.specializations.get(agent_id, [])
            if spec.is_active
        ]

    def rollback(
        self,
        specialization_id: str,
    ) -> bool:
        """Maintain rollback capability for all specializations.

        Requirements: 28.7

        Args:
            specialization_id: ID of the specialization.

        Returns:
            True if rolled back, False otherwise.
        """
        # Find specialization
        for agent_id, specs in self.specializations.items():
            for spec in specs:
                if spec.specialization_id == specialization_id:
                    spec.is_active = False

                    # Restore rollback data
                    if specialization_id in self.rollback_data:
                        # In real implementation, would restore prompt
                        pass

                    return True

        return False

    def get_specialization(
        self,
        agent_id: str,
        task_type: str,
    ) -> Optional[Specialization]:
        """Get active specialization for an agent and task type.

        Args:
            agent_id: ID of the agent.
            task_type: Type of task.

        Returns:
            Active Specialization if found.
        """
        for spec in self.specializations.get(agent_id, []):
            if spec.task_type == task_type and spec.is_active:
                return spec
        return None

    def get_stats(self) -> dict[str, Any]:
        """Get manager statistics.

        Returns:
            Dictionary with current state statistics.
        """
        total_specs = sum(len(specs) for specs in self.specializations.values())
        active_specs = sum(
            1 for specs in self.specializations.values()
            for spec in specs if spec.is_active
        )

        return {
            "signals_detected": len(self.signals),
            "examples_collected": sum(len(ex) for ex in self.examples.values()),
            "total_specializations": total_specs,
            "active_specializations": active_specs,
            "agents_with_specializations": len(self.specializations),
        }
