"""Multi-agent consensus mechanism for decision making.

This module provides consensus algorithms for coordinating decisions
across multiple agents in the Jervis multi-agent system.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any


class ConsensusAlgorithm(str, Enum):
    """Supported consensus algorithms for multi-agent decision making.

    Attributes:
        MAJORITY: Simple majority vote - decision with most votes wins.
        WEIGHTED: Weighted voting based on agent expertise relevance.
        UNANIMOUS: Requires all agents to agree on the decision.
        DELEGATED_AUTHORITY: A designated agent makes the final decision.
    """

    MAJORITY = "majority"
    WEIGHTED = "weighted"
    UNANIMOUS = "unanimous"
    DELEGATED_AUTHORITY = "delegated_authority"


@dataclass
class Vote:
    """A single agent's vote on a decision.

    Represents an individual agent's contribution to a consensus process,
    including their decision, confidence level, and supporting rationale.

    Attributes:
        agent_id: Unique identifier of the voting agent.
        decision: The agent's decision or choice. Can be any type depending
            on the question being voted on.
        confidence: Confidence level in the decision, from 0.0 (no confidence)
            to 1.0 (full confidence).
        rationale: Explanation of why the agent made this decision.
        timestamp: When the vote was cast. Defaults to current time.

    Example:
        >>> vote = Vote(
        ...     agent_id="research_agent",
        ...     decision="option_a",
        ...     confidence=0.85,
        ...     rationale="Based on analysis of available data"
        ... )
    """

    agent_id: str
    decision: Any
    confidence: float
    rationale: str
    timestamp: datetime = field(default_factory=datetime.now)

    def __post_init__(self) -> None:
        """Validate vote attributes after initialization."""
        if not self.agent_id:
            raise ValueError("agent_id cannot be empty")
        if not 0.0 <= self.confidence <= 1.0:
            raise ValueError(f"confidence must be between 0.0 and 1.0, got {self.confidence}")


class NegotiationState(str, Enum):
    """State of a negotiation process.

    Represents the lifecycle stages of a consensus negotiation process.

    Attributes:
        INITIALIZED: Negotiation has been set up but voting has not started.
        VOTING: Agents are currently casting their votes.
        NEGOTIATING: Agents are negotiating to reach consensus.
        RESOLVED: A decision has been reached successfully.
        ESCALATED: Decision was escalated to a supervisor.
        TIMEOUT: Negotiation failed due to timeout.
    """

    INITIALIZED = "initialized"
    VOTING = "voting"
    NEGOTIATING = "negotiating"
    RESOLVED = "resolved"
    ESCALATED = "escalated"
    TIMEOUT = "timeout"


@dataclass
class ConsensusResult:
    """Result of a consensus process.

    Records the outcome of a multi-agent decision-making process, including
    the final decision, all votes cast, and metadata about the process.

    Attributes:
        decision: The final decision reached. Can be any type depending on
            the question being decided.
        algorithm: The consensus algorithm used to reach this decision.
        votes: List of all votes cast by participating agents.
        confidence: Overall confidence in the decision, from 0.0 to 1.0.
            Typically calculated as an aggregate of vote confidences.
        participation_rate: Fraction of invited agents who cast votes.
            Value between 0.0 and 1.0.
        negotiation_rounds: Number of negotiation rounds required to reach
            consensus. 0 if decision was reached in initial voting.
        rationale_history: Chronological list of rationales from negotiation
            rounds, useful for audit and explanation.

    Example:
        >>> result = ConsensusResult(
        ...     decision="option_b",
        ...     algorithm=ConsensusAlgorithm.MAJORITY,
        ...     votes=[vote1, vote2, vote3],
        ...     confidence=0.75,
        ...     participation_rate=1.0,
        ...     negotiation_rounds=1,
        ...     rationale_history=["Initial vote split 2-1 for option_b"]
        ... )
    """

    decision: Any
    algorithm: ConsensusAlgorithm
    votes: list[Vote]
    confidence: float
    participation_rate: float
    negotiation_rounds: int
    rationale_history: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        """Validate consensus result attributes after initialization."""
        if not 0.0 <= self.confidence <= 1.0:
            raise ValueError(
                f"confidence must be between 0.0 and 1.0, got {self.confidence}"
            )
        if not 0.0 <= self.participation_rate <= 1.0:
            raise ValueError(
                f"participation_rate must be between 0.0 and 1.0, got {self.participation_rate}"
            )
        if self.negotiation_rounds < 0:
            raise ValueError(
                f"negotiation_rounds cannot be negative, got {self.negotiation_rounds}"
            )

    def get_vote_count(self) -> int:
        """Return the total number of votes cast.

        Returns:
            Number of votes in this consensus result.
        """
        return len(self.votes)

    def get_votes_by_decision(self, decision: Any) -> list[Vote]:
        """Filter votes by a specific decision value.

        Args:
            decision: The decision value to filter by.

        Returns:
            List of votes that match the given decision.
        """
        return [v for v in self.votes if v.decision == decision]

    def get_average_confidence(self) -> float:
        """Calculate the average confidence across all votes.

        Returns:
            Average confidence value, or 0.0 if no votes were cast.
        """
        if not self.votes:
            return 0.0
        return sum(v.confidence for v in self.votes) / len(self.votes)

    def was_unanimous(self) -> bool:
        """Check if all votes agreed on the same decision.

        Returns:
            True if all votes have the same decision value, False otherwise.
        """
        if not self.votes:
            return False
        first_decision = self.votes[0].decision
        return all(v.decision == first_decision for v in self.votes)

    def to_dict(self) -> dict[str, Any]:
        """Convert the consensus result to a dictionary.

        Returns:
            Dictionary representation of the consensus result,
            suitable for serialization.
        """
        return {
            "decision": self.decision,
            "algorithm": self.algorithm.value,
            "votes": [
                {
                    "agent_id": v.agent_id,
                    "decision": v.decision,
                    "confidence": v.confidence,
                    "rationale": v.rationale,
                    "timestamp": v.timestamp.isoformat(),
                }
                for v in self.votes
            ],
            "confidence": self.confidence,
            "participation_rate": self.participation_rate,
            "negotiation_rounds": self.negotiation_rounds,
            "rationale_history": self.rationale_history,
        }

from typing import Any, Optional, TYPE_CHECKING
import asyncio
import logging

if TYPE_CHECKING:
    from jarvis_ai.agents.supervisor import SupervisorAgent


class ConsensusMechanism:
    """Multi-agent decision making through voting and negotiation.
    
    Provides various consensus algorithms for coordinating decisions
    across multiple agents in the Jervis multi-agent system.
    
    Attributes:
        MAX_NEGOTIATION_ROUNDS: Maximum negotiation rounds (default 3).
        DEFAULT_TIMEOUT: Default timeout for vote collection in seconds (default 60).
    
    Requirements: 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 3.7
    """
    
    MAX_NEGOTIATION_ROUNDS: int = 3
    DEFAULT_TIMEOUT: float = 60.0
    
    def __init__(self) -> None:
        """Initialize the consensus mechanism."""
        self._algorithms: dict[ConsensusAlgorithm, Any] = {
            ConsensusAlgorithm.MAJORITY: self.majority_vote,
            ConsensusAlgorithm.WEIGHTED: self.weighted_vote,
            ConsensusAlgorithm.UNANIMOUS: self.unanimous_vote,
            ConsensusAlgorithm.DELEGATED_AUTHORITY: None,  # Handled separately
        }
        self._active_negotiations: dict[str, NegotiationState] = {}
        self._voting_history: list[ConsensusResult] = []
    
    async def solicit_votes(
        self,
        agents: list[str],
        question: str,
        timeout: float = DEFAULT_TIMEOUT
    ) -> list[Vote]:
        """Collect votes from specified agents.
        
        Sends the question to all specified agents and waits for their votes
        within the timeout period.
        
        Args:
            agents: List of agent IDs to solicit votes from.
            question: The question or decision to vote on.
            timeout: Maximum time to wait for votes in seconds.
            
        Returns:
            List of Vote instances collected within the timeout.
        """
        votes: list[Vote] = []
        
        # This is a placeholder - in real implementation, this would
        # send messages to agents via the communication bus and collect responses
        # For now, we return an empty list as this requires integration
        # with the actual agent messaging system
        
        return votes
    
    def weighted_vote(
        self,
        votes: list[Vote],
        expertise_weights: dict[str, float]
    ) -> Any:
        """Apply expertise-based weighted voting.
        
        Each vote is weighted by the agent's expertise weight.
        The decision with the highest total weighted votes wins.
        
        Args:
            votes: List of votes to process.
            expertise_weights: Dictionary mapping agent_id to weight (0.0-1.0).
            
        Returns:
            The winning decision value.
        """
        if not votes:
            return None
        
        decision_scores: dict[Any, float] = {}
        
        for vote in votes:
            weight = expertise_weights.get(vote.agent_id, 1.0)
            weighted_confidence = vote.confidence * weight
            
            if vote.decision not in decision_scores:
                decision_scores[vote.decision] = 0.0
            decision_scores[vote.decision] += weighted_confidence
        
        # Return decision with highest weighted score
        return max(decision_scores.keys(), key=lambda d: decision_scores[d])
    
    def majority_vote(self, votes: list[Vote]) -> Any:
        """Simple majority decision.
        
        The decision with the most votes wins.
        
        Args:
            votes: List of votes to process.
            
        Returns:
            The majority decision, or None if no votes.
        """
        if not votes:
            return None
        
        decision_counts: dict[Any, int] = {}
        
        for vote in votes:
            if vote.decision not in decision_counts:
                decision_counts[vote.decision] = 0
            decision_counts[vote.decision] += 1
        
        # Return decision with most votes
        return max(decision_counts.keys(), key=lambda d: decision_counts[d])
    
    def unanimous_vote(self, votes: list[Vote]) -> Optional[Any]:
        """Require all agents to agree.
        
        Returns None if votes are not unanimous.
        
        Args:
            votes: List of votes to process.
            
        Returns:
            The unanimous decision, or None if not unanimous.
        """
        if not votes:
            return None
        
        first_decision = votes[0].decision
        
        for vote in votes:
            if vote.decision != first_decision:
                return None
        
        return first_decision
    
    async def delegated_authority(
        self,
        delegate_agent: str,
        question: str
    ) -> Any:
        """Delegate decision to a single agent.
        
        The designated agent has full authority to make the decision.
        
        Args:
            delegate_agent: ID of the agent with decision authority.
            question: The question or decision to delegate.
            
        Returns:
            The delegate agent's decision.
        """
        # This is a placeholder - in real implementation, this would
        # send a message to the delegate agent and wait for their response
        # via the communication bus
        
        return None
    
    async def negotiate(
        self,
        votes: list[Vote],
        max_rounds: int = MAX_NEGOTIATION_ROUNDS
    ) -> ConsensusResult:
        """Run negotiation rounds to reach consensus.
        
        If initial voting doesn't reach consensus, agents negotiate
        by sharing rationale and adjusting positions.
        
        Args:
            votes: Initial votes from agents.
            max_rounds: Maximum negotiation rounds (default 3).
            
        Returns:
            ConsensusResult with final decision and negotiation history.
        """
        if not votes:
            return ConsensusResult(
                decision=None,
                algorithm=ConsensusAlgorithm.MAJORITY,
                votes=[],
                confidence=0.0,
                participation_rate=0.0,
                negotiation_rounds=0,
                rationale_history=["No votes received"],
            )
        
        negotiation_state = NegotiationState.INITIALIZED
        rationale_history: list[str] = []
        current_votes = votes.copy()
        
        for round_num in range(max_rounds):
            negotiation_state = NegotiationState.NEGOTIATING
            
            # Check if we already have consensus
            if self.unanimous_vote(current_votes) is not None:
                negotiation_state = NegotiationState.RESOLVED
                rationale_history.append(f"Consensus reached unanimously in round {round_num}")
                break
            
            # Try majority vote
            majority = self.majority_vote(current_votes)
            if majority is not None:
                # Check if majority is strong enough (> 50%)
                majority_count = sum(1 for v in current_votes if v.decision == majority)
                if majority_count > len(current_votes) / 2:
                    negotiation_state = NegotiationState.RESOLVED
                    rationale_history.append(
                        f"Majority consensus reached in round {round_num}: {majority}"
                    )
                    break
            
            # Record negotiation round
            rationale_history.append(
                f"Round {round_num}: No consensus, continuing negotiation"
            )
            
            # In a real implementation, we would:
            # 1. Share rationales between agents
            # 2. Allow agents to update their votes
            # 3. Run another round of voting
        
        # Final decision
        final_decision = self.majority_vote(current_votes)
        participation_rate = len(current_votes) / max(len(current_votes), 1)
        avg_confidence = sum(v.confidence for v in current_votes) / max(len(current_votes), 1)
        
        result = ConsensusResult(
            decision=final_decision,
            algorithm=ConsensusAlgorithm.MAJORITY,
            votes=current_votes,
            confidence=avg_confidence,
            participation_rate=participation_rate,
            negotiation_rounds=min(round_num + 1, max_rounds),
            rationale_history=rationale_history,
        )
        
        self._voting_history.append(result)
        return result
    
    async def escalate(
        self,
        supervisor: "SupervisorAgent",
        question: str,
        context: dict[str, Any]
    ) -> Any:
        """Escalate to supervisor for final decision.
        
        Used when consensus cannot be reached through voting or negotiation.
        
        Args:
            supervisor: The SupervisorAgent to escalate to.
            question: The question or decision to escalate.
            context: Additional context for the decision.
            
        Returns:
            The supervisor's final decision.
        """
        # This is a placeholder - in real implementation, this would
        # call the supervisor's decision-making method
        
        return None
    
    def get_voting_history(self) -> list[ConsensusResult]:
        """Get history of all consensus results.
        
        Returns:
            List of all ConsensusResult instances recorded.
        """
        return self._voting_history.copy()
    
    def clear_history(self) -> None:
        """Clear the voting history."""
        self._voting_history.clear()

