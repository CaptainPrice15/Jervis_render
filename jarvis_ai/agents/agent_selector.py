"""Context-aware agent selection for task assignment.

Requirements: 29.1-29.7
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional


@dataclass
class AgentCandidate:
    """A candidate agent for task assignment.

    Attributes:
        agent_id: ID of the agent.
        capabilities: Set of capabilities.
        current_load: Current load (0.0-1.0).
        success_rate: Historical success rate (0.0-1.0).
        last_task_type: Type of last completed task.
        last_task_time: When last task was completed.
    """

    agent_id: str
    capabilities: set[str] = field(default_factory=set)
    current_load: float = 0.0
    success_rate: float = 0.5
    last_task_type: Optional[str] = None
    last_task_time: Optional[datetime] = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "agent_id": self.agent_id,
            "capabilities": list(self.capabilities),
            "current_load": self.current_load,
            "success_rate": self.success_rate,
            "last_task_type": self.last_task_type,
            "last_task_time": self.last_task_time.isoformat() if self.last_task_time else None,
        }


@dataclass
class SelectionResult:
    """Result of agent selection."""

    selected_agent: Optional[str]
    candidates_evaluated: int
    scores: dict[str, float]
    reason: str
    timestamp: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> dict[str, Any]:
        return {
            "selected_agent": self.selected_agent,
            "candidates_evaluated": self.candidates_evaluated,
            "scores": self.scores,
            "reason": self.reason,
            "timestamp": self.timestamp.isoformat(),
        }


@dataclass
class AgentSelector:
    """Context-aware agent selection for tasks.

    Analyzes requirements, ranks candidates, applies load balancing,
    and logs selection reasoning.

    Requirements: 29.1-29.7

    Attributes:
        candidates: Known agent candidates.
        selection_log: History of selections.
        capability_registry: Capability to agent mapping.
        experience_weights: Weights for recent experience.
    """

    candidates: dict[str, AgentCandidate] = field(default_factory=dict)
    selection_log: list[SelectionResult] = field(default_factory=list)
    capability_registry: dict[str, list[str]] = field(default_factory=dict)
    experience_weights: dict[str, float] = field(default_factory=dict)

    def register_agent(
        self,
        agent_id: str,
        capabilities: set[str],
        success_rate: float = 0.5,
    ) -> None:
        """Register an agent as a candidate.

        Args:
            agent_id: ID of the agent.
            capabilities: Set of capabilities.
            success_rate: Historical success rate.
        """
        self.candidates[agent_id] = AgentCandidate(
            agent_id=agent_id,
            capabilities=capabilities,
            success_rate=success_rate,
        )

        # Update capability registry
        for cap in capabilities:
            if cap not in self.capability_registry:
                self.capability_registry[cap] = []
            if agent_id not in self.capability_registry[cap]:
                self.capability_registry[cap].append(agent_id)

    def unregister_agent(self, agent_id: str) -> None:
        """Unregister an agent.

        Args:
            agent_id: ID of the agent.
        """
        if agent_id in self.candidates:
            capabilities = self.candidates[agent_id].capabilities
            del self.candidates[agent_id]

            # Update capability registry
            for cap in capabilities:
                if cap in self.capability_registry:
                    self.capability_registry[cap] = [
                        a for a in self.capability_registry[cap] if a != agent_id
                    ]

    def analyze_requirements(
        self,
        task_description: str,
        context: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        """Analyze task requirements and context.

        Requirements: 29.1

        Args:
            task_description: Description of the task.
            context: Task context.

        Returns:
            Dictionary of requirements.
        """
        requirements = {
            "task_type": "general",
            "required_capabilities": set(),
            "preferred_capabilities": set(),
            "priority": "normal",
        }

        # Analyze task description for type and capabilities
        desc_lower = task_description.lower()

        # Task type detection
        if "research" in desc_lower or "search" in desc_lower:
            requirements["task_type"] = "research"
            requirements["required_capabilities"].add("web_search")
        elif "code" in desc_lower or "program" in desc_lower:
            requirements["task_type"] = "coding"
            requirements["required_capabilities"].add("code_generation")
        elif "data" in desc_lower or "analyze" in desc_lower:
            requirements["task_type"] = "analysis"
            requirements["required_capabilities"].add("data_analysis")
        elif "email" in desc_lower:
            requirements["task_type"] = "communication"
            requirements["required_capabilities"].add("email")

        # Override with context if provided
        if context:
            if "required_capabilities" in context:
                requirements["required_capabilities"].update(context["required_capabilities"])
            if "preferred_capabilities" in context:
                requirements["preferred_capabilities"].update(context["preferred_capabilities"])
            if "priority" in context:
                requirements["priority"] = context["priority"]

        requirements["required_capabilities"] = list(requirements["required_capabilities"])
        requirements["preferred_capabilities"] = list(requirements["preferred_capabilities"])

        return requirements

    def rank_candidates(
        self,
        requirements: dict[str, Any],
        candidates: Optional[list[str]] = None,
    ) -> list[tuple[str, float]]:
        """Rank candidates by suitability score.

        Requirements: 29.2, 29.3

        Args:
            requirements: Task requirements.
            candidates: Optional list of candidate IDs to consider.

        Returns:
            List of (agent_id, score) tuples sorted by score.
        """
        candidate_ids = candidates or list(self.candidates.keys())
        scores = {}

        required_caps = set(requirements.get("required_capabilities", []))
        preferred_caps = set(requirements.get("preferred_capabilities", []))

        for agent_id in candidate_ids:
            if agent_id not in self.candidates:
                continue

            candidate = self.candidates[agent_id]

            # Calculate suitability score
            score = 0.0

            # Capability match
            has_required = required_caps.issubset(candidate.capabilities)
            if not has_required:
                continue  # Skip agents without required capabilities

            # Base score for having required capabilities
            score += 0.3

            # Bonus for preferred capabilities
            preferred_match = len(preferred_caps & candidate.capabilities)
            score += 0.1 * preferred_match

            # Success rate factor
            score += 0.3 * candidate.success_rate

            # Availability factor (inverse of load)
            score += 0.2 * (1.0 - candidate.current_load)

            # Experience factor
            exp_weight = self.experience_weights.get(agent_id, 0.5)
            score += 0.1 * exp_weight

            scores[agent_id] = score

        # Sort by score descending
        ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)
        return ranked

    def apply_load_balancing(
        self,
        candidates: list[tuple[str, float]],
        load_threshold: float = 0.8,
    ) -> list[tuple[str, float]]:
        """Apply load balancing when multiple agents equally suitable.

        Requirements: 29.4

        Args:
            candidates: Ranked candidates.
            load_threshold: Load threshold for exclusion.

        Returns:
            Rebalanced candidate list.
        """
        if len(candidates) <= 1:
            return candidates

        # Filter out overloaded agents
        filtered = [
            (aid, score) for aid, score in candidates
            if self.candidates[aid].current_load < load_threshold
        ]

        if not filtered:
            # All overloaded, return original
            return candidates

        return filtered

    def prefer_experienced(
        self,
        task_type: str,
        candidates: list[tuple[str, float]],
    ) -> list[tuple[str, float]]:
        """Prefer agents with recent relevant experience.

        Requirements: 29.5

        Args:
            task_type: Type of task.
            candidates: Ranked candidates.

        Returns:
            Adjusted candidate list.
        """
        adjusted = []

        for agent_id, score in candidates:
            candidate = self.candidates[agent_id]

            # Boost score if recently completed similar task
            if candidate.last_task_type == task_type:
                score *= 1.2  # 20% boost

            adjusted.append((agent_id, score))

        # Re-sort after adjustment
        return sorted(adjusted, key=lambda x: x[1], reverse=True)

    def suggest_creation(
        self,
        requirements: dict[str, Any],
    ) -> Optional[dict[str, Any]]:
        """Suggest agent creation when no suitable agent available.

        Requirements: 29.6

        Args:
            requirements: Task requirements.

        Returns:
            Suggestion dictionary or None.
        """
        required_caps = set(requirements.get("required_capabilities", []))

        # Check if any agent has required capabilities
        for candidate in self.candidates.values():
            if required_caps.issubset(candidate.capabilities):
                return None  # Suitable agent exists

        # Need to create new agent
        return {
            "action": "create_agent",
            "required_capabilities": list(required_caps),
            "reason": "No existing agent has required capabilities",
        }

    def log_reasoning(
        self,
        task_id: str,
        selection: SelectionResult,
    ) -> None:
        """Log selection reasoning for audit.

        Requirements: 29.7

        Args:
            task_id: ID of the task.
            selection: The selection result.
        """
        self.selection_log.append(selection)

    def select(
        self,
        task_description: str,
        task_id: Optional[str] = None,
        context: Optional[dict[str, Any]] = None,
        exclude_agents: Optional[set[str]] = None,
    ) -> SelectionResult:
        """Select the best agent for a task.

        Args:
            task_description: Description of the task.
            task_id: Optional task ID.
            context: Task context.
            exclude_agents: Agents to exclude from selection.

        Returns:
            SelectionResult with chosen agent.
        """
        # Analyze requirements
        requirements = self.analyze_requirements(task_description, context)

        # Get candidate list
        candidate_ids = [
            aid for aid in self.candidates.keys()
            if not exclude_agents or aid not in exclude_agents
        ]

        # Rank candidates
        ranked = self.rank_candidates(requirements, candidate_ids)

        if not ranked:
            # No suitable agent
            suggestion = self.suggest_creation(requirements)
            result = SelectionResult(
                selected_agent=None,
                candidates_evaluated=0,
                scores={},
                reason="No suitable agent found" + (
                    f". Suggestion: {suggestion}" if suggestion else ""
                ),
            )
        else:
            # Apply load balancing
            balanced = self.apply_load_balancing(ranked)

            # Prefer experienced
            task_type = requirements.get("task_type", "general")
            final = self.prefer_experienced(task_type, balanced)

            selected = final[0][0] if final else None
            scores = dict(final[:5])  # Top 5 scores

            result = SelectionResult(
                selected_agent=selected,
                candidates_evaluated=len(candidate_ids),
                scores=scores,
                reason=f"Selected based on capability match and load balancing",
            )

        # Log selection
        self.log_reasoning(task_id or "unknown", result)

        return result

    def update_agent_load(self, agent_id: str, load: float) -> None:
        """Update an agent's current load.

        Args:
            agent_id: ID of the agent.
            load: New load value (0.0-1.0).
        """
        if agent_id in self.candidates:
            self.candidates[agent_id].current_load = load

    def update_agent_success_rate(
        self,
        agent_id: str,
        success: bool,
    ) -> None:
        """Update an agent's success rate.

        Args:
            agent_id: ID of the agent.
            success: Whether last task succeeded.
        """
        if agent_id in self.candidates:
            current = self.candidates[agent_id].success_rate
            # Exponential moving average
            alpha = 0.1
            self.candidates[agent_id].success_rate = (
                alpha * (1.0 if success else 0.0) + (1 - alpha) * current
            )

    def get_stats(self) -> dict[str, Any]:
        """Get selector statistics.

        Returns:
            Dictionary with current state statistics.
        """
        return {
            "registered_agents": len(self.candidates),
            "capability_types": len(self.capability_registry),
            "selections_made": len(self.selection_log),
            "average_candidates_evaluated": (
                sum(s.candidates_evaluated for s in self.selection_log) / len(self.selection_log)
                if self.selection_log else 0
            ),
        }
