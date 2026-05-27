from jarvis_ai.agents.base import SpecialistAgent
from jarvis_ai.agents.manager import AgentManager
from jarvis_ai.agents.factory import AgentFactory, ROLE_TEMPLATES
from jarvis_ai.agents.protocol import (
    AgentCommunicationBus,
    AgentMessage,
    MessageResponse,
    MessagePriority,
    MessageEncoding,
    QueuedMessage,
    BusMetrics,
)
from jarvis_ai.agents.supervisor import SupervisorAgent, CoordinationPlan, ProgressEvent, Strategy
from jarvis_ai.agents.learning import AgentSkillMemory, SuccessPattern
from jarvis_ai.agents.tool_negotiation import ToolNegotiator, ToolGrant
from jarvis_ai.agents.orchestration import AgentOrchestrator, OrchestrationResult
from jarvis_ai.agents.health import HealthStatus, HealthMetrics, AgentHealthRecord, AgentHealthMonitor

# Phase 2: Shared Working Memory
from jarvis_ai.agents.shared_memory import (
    SharedWorkingMemory,
    KnowledgeEntry,
    ConflictResolution,
)

# Phase 3: Consensus Mechanism
from jarvis_ai.agents.consensus import (
    ConsensusMechanism,
    ConsensusAlgorithm,
    Vote,
    NegotiationState,
    ConsensusResult,
)

# Phase 4: Collaboration Session Management
from jarvis_ai.agents.collaboration import (
    CollaborationSession,
    CollaborationSessionManager,
    SessionStatus,
    AgentRole,
)

# Phase 6: Dynamic Agent Spawning
from jarvis_ai.agents.lifecycle import (
    DynamicAgentSpawner,
    AgentTemplate,
    SpawnEvent,
    SpawnPolicy,
    SpawnEventType,
)

# Phase 7: Agent Resource Management
from jarvis_ai.agents.resource_manager import (
    AgentResourceManager,
    ResourceQuota,
    CircuitBreaker,
    CircuitState,
    AuditLogEntry,
)

# Phase 8: Priority-Based Task Scheduling
from jarvis_ai.agents.scheduler import (
    TaskScheduler,
    ScheduledTask,
    TaskPriority,
    TaskStatus,
)

# Phase 10: Auto-Recovery System
from jarvis_ai.agents.recovery import (
    AutoRecoverySystem,
    RecoveryState,
    RecoveryAttempt,
    RecoveryPolicy,
    RecoveryStrategy,
    BackoffStrategy,
)

# Phase 13: Performance Analytics and Optimization
from jarvis_ai.agents.analytics import (
    AgentPerformanceAnalytics,
    PerformanceMetric,
    MetricType,
    TrendAnalysis,
    PerformanceReport,
)
from jarvis_ai.agents.prompt_optimizer import PromptOptimizer, PromptVariation, PromptVersion
from jarvis_ai.agents.tool_learner import ToolUsageLearner, ToolSequence, ToolPattern

# Phase 14: Failure Recognition and Capability Expansion
from jarvis_ai.agents.failure import (
    FailurePatternRecognizer,
    FailurePattern,
    FailureContext,
    FailureCategory,
)
from jarvis_ai.agents.capability_expander import CapabilityExpander, Capability, CapabilityStatus

# Phase 15: Quality Assurance - Output Validation
from jarvis_ai.agents.validation import OutputValidator, ValidationResult, ValidationSeverity

# Phase 16: Quality Assurance - Cross-Agent Verification and Confidence
from jarvis_ai.agents.verification import CrossAgentVerifier, VerificationResult, VerificationVote
from jarvis_ai.agents.confidence import ConfidenceScorer, ConfidenceResult, ConfidenceBreakdown
from jarvis_ai.agents.human_loop import HumanLoopManager, Checkpoint, CheckpointDecision

# Phase 17: Integration
from jarvis_ai.agents.hierarchy import (
    HierarchicalAgentTeam,
    TeamRole,
    TeamMember,
    TeamMetrics,
)
from jarvis_ai.agents.load_balancer import LoadBalancer, BalanceStrategy, AgentLoad
from jarvis_ai.agents.specialization_manager import SpecializationManager, Specialization
from jarvis_ai.agents.agent_selector import AgentSelector, AgentCandidate, SelectionResult
from jarvis_ai.agents.agent_state_persistence import AgentStatePersistence, StateCheckpoint
from jarvis_ai.agents.message_parser import MessageParser, ParseResult
from jarvis_ai.agents.metrics_exporter import MetricsExporter, MetricPoint, ExportEndpoint

# Phase 11: Specialist Agents - Automation
from jarvis_ai.agents.automation_agent import (
    create_automation_agent,
    validate_workflow,
    validate_cron_expression,
    Workflow,
    Trigger,
    Action,
    Condition,
    RetryPolicy,
    Macro,
    ExecutionResult,
    WorkflowValidationResult,
)

# Phase 18: Agentic AI Enhancements
from jarvis_ai.agents.hierarchical_factory import (
    HierarchicalAgentFactory,
    ResourceBudget,
    ResourcePool,
    AgentSpawnRequest,
    ResourceExhaustedError,
)
from jarvis_ai.agents.bdi import (
    BDIBrain,
    Belief,
    Desire,
    Intention,
)
from jarvis_ai.agents.bdi_integration import (
    BDIIntegratedBrain,
    EnhancedBrainContext,
    enhance_brain_context,
)
from jarvis_ai.agents.failure_learning import (
    FailureLearner,
    LearnedPattern,
    RecoveryRecord,
)
from jarvis_ai.agents.protocol_v2 import (
    EnhancedCommBus,
    ChannelType,
    ChannelSubscription,
    RateLimit,
    MessageHistory,
)

__all__ = [
    # Core
    "SpecialistAgent",
    "AgentManager",
    "AgentFactory",
    "ROLE_TEMPLATES",
    "AgentCommunicationBus",
    "AgentMessage",
    "MessageResponse",
    "MessagePriority",
    "MessageEncoding",
    "QueuedMessage",
    "BusMetrics",
    "SupervisorAgent",
    "CoordinationPlan",
    "ProgressEvent",
    "Strategy",
    "AgentSkillMemory",
    "SuccessPattern",
    "ToolNegotiator",
    "ToolGrant",
    "AgentOrchestrator",
    "OrchestrationResult",
    "HealthStatus",
    "HealthMetrics",
    "AgentHealthRecord",
    "AgentHealthMonitor",
    # Phase 2
    "SharedWorkingMemory",
    "KnowledgeEntry",
    "ConflictResolution",
    # Phase 3
    "ConsensusMechanism",
    "ConsensusAlgorithm",
    "Vote",
    "NegotiationState",
    "ConsensusResult",
    # Phase 4
    "CollaborationSession",
    "CollaborationSessionManager",
    "SessionStatus",
    "AgentRole",
    # Phase 6
    "DynamicAgentSpawner",
    "AgentTemplate",
    "SpawnEvent",
    "SpawnPolicy",
    "SpawnEventType",
    # Phase 7
    "AgentResourceManager",
    "ResourceQuota",
    "CircuitBreaker",
    "CircuitState",
    "AuditLogEntry",
    # Phase 8
    "TaskScheduler",
    "ScheduledTask",
    "TaskPriority",
    "TaskStatus",
    # Phase 10
    "AutoRecoverySystem",
    "RecoveryState",
    "RecoveryAttempt",
    "RecoveryPolicy",
    "RecoveryStrategy",
    "BackoffStrategy",
    # Phase 13
    "AgentPerformanceAnalytics",
    "PerformanceMetric",
    "MetricType",
    "TrendAnalysis",
    "PerformanceReport",
    "PromptOptimizer",
    "PromptVariation",
    "PromptVersion",
    "ToolUsageLearner",
    "ToolSequence",
    "ToolPattern",
    # Phase 14
    "FailurePatternRecognizer",
    "FailurePattern",
    "FailureContext",
    "FailureCategory",
    "CapabilityExpander",
    "Capability",
    "CapabilityStatus",
    # Phase 15
    "OutputValidator",
    "ValidationResult",
    "ValidationSeverity",
    # Phase 16
    "CrossAgentVerifier",
    "VerificationResult",
    "VerificationVote",
    "ConfidenceScorer",
    "ConfidenceResult",
    "ConfidenceBreakdown",
    "HumanLoopManager",
    "Checkpoint",
    "CheckpointDecision",
    # Phase 17
    "HierarchicalAgentTeam",
    "TeamRole",
    "TeamMember",
    "TeamMetrics",
    "LoadBalancer",
    "BalanceStrategy",
    "AgentLoad",
    "SpecializationManager",
    "Specialization",
    "AgentSelector",
    "AgentCandidate",
    "SelectionResult",
    "AgentStatePersistence",
    "StateCheckpoint",
    "MessageParser",
    "ParseResult",
    "MetricsExporter",
    "MetricPoint",
    "ExportEndpoint",
    # Phase 11: Specialist Agents - Automation
    "create_automation_agent",
    "validate_workflow",
    "validate_cron_expression",
    "Workflow",
    "Trigger",
    "Action",
    "Condition",
    "RetryPolicy",
    "Macro",
    "ExecutionResult",
    "WorkflowValidationResult",
    # Phase 18: Agentic AI Enhancements
    "HierarchicalAgentFactory",
    "ResourceBudget",
    "ResourcePool",
    "AgentSpawnRequest",
    "ResourceExhaustedError",
    "BDIBrain",
    "Belief",
    "Desire",
    "Intention",
    "BDIIntegratedBrain",
    "EnhancedBrainContext",
    "enhance_brain_context",
    "FailureLearner",
    "LearnedPattern",
    "RecoveryRecord",
    "EnhancedCommBus",
    "ChannelType",
    "ChannelSubscription",
    "RateLimit",
    "MessageHistory",
]
