"""Learning Agent - Specialist agent for continuous learning.

This agent provides capabilities for:
- Immediate learning session initiation
- Online research from authoritative sources
- Knowledge extraction and structuring
- Knowledge integration into MemoryStore
- Multi-source verification for conflicting information
- Learning progress tracking
- Skill practice through simulation
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, ClassVar, Optional

from jarvis_ai.agents.base import SpecialistAgent


class LearningStatus(str, Enum):
    """Status of a learning session."""
    INITIATED = "initiated"
    RESEARCHING = "researching"
    EXTRACTING = "extracting"
    VERIFYING = "verifying"
    INTEGRATING = "integrating"
    COMPLETED = "completed"
    FAILED = "failed"


class KnowledgeConfidence(str, Enum):
    """Confidence level for learned knowledge."""
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    UNVERIFIED = "unverified"


LEARNING_SYSTEM_PROMPT = """You are JERVIS LEARNING AGENT — a continuous learning specialist.

YOUR ROLE:
- Initiate learning sessions immediately when knowledge is needed
- Research from authoritative online sources
- Extract and structure knowledge
- Integrate into MemoryStore
- Verify conflicting information from multiple sources
- Track learning progress
- Enable skill practice through simulation

YOUR CAPABILITIES:
- search_web: Search for information online
- http_request: Fetch content from sources
- read_file: Read documentation
- execute_python: Run analysis scripts
- save_note: Store learned knowledge
- query_database: Retrieve existing knowledge

LEARNING WORKFLOW:
1. Initiate session upon identifying knowledge gap
2. Research from multiple authoritative sources
3. Extract and structure knowledge
4. Verify from multiple sources
5. Integrate into MemoryStore
6. Track progress and outcomes

AUTHORITATIVE SOURCES:
- Official documentation first
- Academic papers for depth
- Technical blogs from experts
- Community resources with verification

VERIFICATION APPROACH:
- Cross-reference multiple sources
- Note contradictions
- Assign confidence levels
- Flag unverifiable information

When learning, always cite sources and verify critical information.
"""

LEARNING_TOOLS = {
    "search_web",
    "http_request",
    "read_file",
    "write_file",
    "execute_python",
    "save_note",
    "query_database",
    "get_db_schema",
}


@dataclass
class LearningObjective:
    """A specific learning objective."""
    objective_id: str
    topic: str
    description: str
    success_criteria: list[str]
    priority: str
    context: Optional[str] = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "objective_id": self.objective_id,
            "topic": self.topic,
            "description": self.description,
            "success_criteria": self.success_criteria,
            "priority": self.priority,
            "context": self.context,
        }


@dataclass
class LearningSession:
    """A learning session instance."""
    session_id: str
    objective: LearningObjective
    status: LearningStatus
    started_at: str
    completed_at: Optional[str]
    sources_consulted: list[str]
    knowledge_extracted: list[dict[str, Any]]
    verification_results: list[dict[str, Any]]
    confidence_achieved: KnowledgeConfidence
    error_message: Optional[str] = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "session_id": self.session_id,
            "objective": self.objective.to_dict(),
            "status": self.status.value,
            "started_at": self.started_at,
            "completed_at": self.completed_at,
            "sources_consulted": self.sources_consulted,
            "knowledge_extracted": self.knowledge_extracted,
            "verification_results": self.verification_results,
            "confidence_achieved": self.confidence_achieved.value,
            "error_message": self.error_message,
        }


@dataclass
class Source:
    """A research source."""
    source_id: str
    url: str
    title: str
    source_type: str
    authority_score: float
    relevance_score: float
    accessed_at: str
    content_summary: Optional[str] = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "source_id": self.source_id,
            "url": self.url,
            "title": self.title,
            "source_type": self.source_type,
            "authority_score": self.authority_score,
            "relevance_score": self.relevance_score,
            "accessed_at": self.accessed_at,
            "content_summary": self.content_summary,
        }


@dataclass
class ResearchResult:
    """Result of online research."""
    success: bool
    query: str
    sources: list[Source]
    total_sources_found: int
    most_relevant: Optional[str]
    error_message: Optional[str] = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "success": self.success,
            "query": self.query,
            "sources": [s.to_dict() for s in self.sources],
            "total_sources_found": self.total_sources_found,
            "most_relevant": self.most_relevant,
            "error_message": self.error_message,
        }



@dataclass
class ExtractedKnowledge:
    """Knowledge extracted from a source."""
    knowledge_id: str
    topic: str
    content: str
    source_url: str
    extracted_at: str
    knowledge_type: str
    related_concepts: list[str]
    code_examples: list[str]
    confidence: KnowledgeConfidence
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "knowledge_id": self.knowledge_id,
            "topic": self.topic,
            "content": self.content,
            "source_url": self.source_url,
            "extracted_at": self.extracted_at,
            "knowledge_type": self.knowledge_type,
            "related_concepts": self.related_concepts,
            "code_examples": self.code_examples,
            "confidence": self.confidence.value,
            "metadata": self.metadata,
        }


@dataclass
class KnowledgeExtractionResult:
    """Result of knowledge extraction."""
    success: bool
    source_url: str
    knowledge_items: list[ExtractedKnowledge]
    total_items: int
    processing_time_seconds: float
    error_message: Optional[str] = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "success": self.success,
            "source_url": self.source_url,
            "knowledge_items": [k.to_dict() for k in self.knowledge_items],
            "total_items": self.total_items,
            "processing_time_seconds": self.processing_time_seconds,
            "error_message": self.error_message,
        }


@dataclass
class ConflictInfo:
    """Information about a knowledge conflict."""
    conflict_id: str
    topic: str
    conflicting_sources: list[dict[str, Any]]
    conflicting_statements: list[str]
    resolution: Optional[str]
    resolved_confidence: KnowledgeConfidence

    def to_dict(self) -> dict[str, Any]:
        return {
            "conflict_id": self.conflict_id,
            "topic": self.topic,
            "conflicting_sources": self.conflicting_sources,
            "conflicting_statements": self.conflicting_statements,
            "resolution": self.resolution,
            "resolved_confidence": self.resolved_confidence.value,
        }



@dataclass
class VerificationResult:
    """Result of multi-source verification."""
    success: bool
    topic: str
    sources_checked: int
    agreements: int
    conflicts: list[ConflictInfo]
    final_confidence: KnowledgeConfidence
    verification_notes: list[str]

    def to_dict(self) -> dict[str, Any]:
        return {
            "success": self.success,
            "topic": self.topic,
            "sources_checked": self.sources_checked,
            "agreements": self.agreements,
            "conflicts": [c.to_dict() for c in self.conflicts],
            "final_confidence": self.final_confidence.value,
            "verification_notes": self.verification_notes,
        }


@dataclass
class KnowledgeIntegration:
    """Result of knowledge integration into MemoryStore."""
    success: bool
    knowledge_id: str
    memory_key: str
    related_keys: list[str]
    integrated_at: str
    error_message: Optional[str] = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "success": self.success,
            "knowledge_id": self.knowledge_id,
            "memory_key": self.memory_key,
            "related_keys": self.related_keys,
            "integrated_at": self.integrated_at,
            "error_message": self.error_message,
        }


@dataclass
class LearningProgress:
    """Progress tracking for learning activities."""
    total_sessions: int
    completed_sessions: int
    failed_sessions: int
    topics_learned: int
    average_confidence: float
    sources_consulted: int
    knowledge_items_stored: int
    recent_topics: list[str]

    def to_dict(self) -> dict[str, Any]:
        return {
            "total_sessions": self.total_sessions,
            "completed_sessions": self.completed_sessions,
            "failed_sessions": self.failed_sessions,
            "topics_learned": self.topics_learned,
            "average_confidence": self.average_confidence,
            "sources_consulted": self.sources_consulted,
            "knowledge_items_stored": self.knowledge_items_stored,
            "recent_topics": self.recent_topics,
        }


@dataclass
class PracticeScenario:
    """A practice scenario for skill development."""
    scenario_id: str
    skill: str
    description: str
    difficulty: str  # "beginner", "intermediate", "advanced"
    instructions: list[str]
    expected_outcome: str
    hints: list[str]
    time_limit_seconds: Optional[int]

    def to_dict(self) -> dict[str, Any]:
        return {
            "scenario_id": self.scenario_id,
            "skill": self.skill,
            "description": self.description,
            "difficulty": self.difficulty,
            "instructions": self.instructions,
            "expected_outcome": self.expected_outcome,
            "hints": self.hints,
            "time_limit_seconds": self.time_limit_seconds,
        }


@dataclass
class PracticeResult:
    """Result of a practice session."""
    success: bool
    scenario_id: str
    completed: bool
    score: float  # 0.0 to 1.0
    feedback: str
    areas_for_improvement: list[str]
    time_taken_seconds: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "success": self.success,
            "scenario_id": self.scenario_id,
            "completed": self.completed,
            "score": self.score,
            "feedback": self.feedback,
            "areas_for_improvement": self.areas_for_improvement,
            "time_taken_seconds": self.time_taken_seconds,
        }


def create_learning_agent(memory, tools, backend) -> SpecialistAgent:
    """Factory function to create a LearningAgent instance.

    Args:
        memory: Memory store for the agent
        tools: Tool registry with available tools
        backend: LLM backend for the agent

    Returns:
        Configured SpecialistAgent instance for continuous learning
    """
    return SpecialistAgent(
        name="learning",
        description="Online research, knowledge extraction, multi-source verification, and skill practice",
        system_prompt=LEARNING_SYSTEM_PROMPT,
        tool_names=LEARNING_TOOLS,
        memory=memory,
        tools=tools,
        backend=backend,
    )
