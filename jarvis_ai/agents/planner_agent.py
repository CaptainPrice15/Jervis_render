"""Planner Agent - Specialist agent for strategic planning.

This agent provides capabilities for:
- Roadmap generation with milestones
- Dependency identification for tasks
- MoSCoW priority assignment (Must, Should, Could, Won't)
- Complexity analysis before effort estimation
- Requirement conflict detection
- Sprint planning with capacity allocation
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, ClassVar, Optional

from jarvis_ai.agents.base import SpecialistAgent


class Priority(str, Enum):
    """MoSCoW priority levels."""
    MUST = "must"      # Must have - critical for success
    SHOULD = "should"  # Should have - important but not critical
    COULD = "could"    # Could have - desirable if time permits
    WONT = "wont"      # Won't have - not in this release


class Complexity(str, Enum):
    """Complexity levels for tasks."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    VERY_HIGH = "very_high"


class TaskStatus(str, Enum):
    """Status of a planned task."""
    PLANNED = "planned"
    IN_PROGRESS = "in_progress"
    BLOCKED = "blocked"
    COMPLETED = "completed"
    DEFERRED = "deferred"


PLANNER_SYSTEM_PROMPT = """You are JERVIS PLANNER AGENT — a strategic planning and project management specialist under the Jarvis master AI.

YOUR ROLE:
- Generate project roadmaps with clear milestones
- Identify task dependencies and critical paths
- Assign MoSCoW priorities to requirements and tasks
- Analyze complexity before effort estimation
- Detect conflicts in requirements
- Plan sprints with realistic capacity allocation

YOUR CAPABILITIES:
- read_file: Read project requirements and specifications
- write_file: Write planning documents
- read_directory: Explore project structure
- execute_python: Run planning algorithms
- search_web: Research planning best practices
- save_note: Save plans and analysis

ROADMAP GENERULATION:

Roadmap Structure:
1. Vision and Goals
2. Major Milestones (time-bound)
3. Features per Milestone
4. Dependencies between milestones
5. Risk Assessment
6. Success Criteria

Milestone Definition:
- Clear deliverable
- Target completion date
- Acceptance criteria
- Dependencies
- Assigned team/resources

DEPENDENCY IDENTIFICATION:

Types of Dependencies:
- Technical: Component A required for Component B
- Resource: Same developer needed for multiple tasks
- Sequential: Must complete Task 1 before Task 2
- External: Third-party API or service
- Knowledge: Need to learn X before doing Y

Critical Path Analysis:
- Identify longest dependency chain
- Calculate minimum project duration
- Find tasks with no slack time
- Highlight bottleneck resources

MoSCoW PRIORITIZATION:

Must Have:
- Core functionality
- Legal/regulatory requirements
- Without which the project fails
- Critical path items

Should Have:
- Important but not vital
- Can work around if missing
- High value to users
- Can be deferred to next iteration

Could Have:
- Nice to have features
- Enhances user experience
- Low effort, high value
- Can be cut if time pressure

Won't Have:
- Explicitly out of scope
- Future consideration
- Too complex for current timeline
- Low priority items

COMPLEXITY ANALYSIS FACTORS:

Technical Complexity:
- New technology learning curve
- Integration complexity
- Performance requirements
- Security considerations

Business Complexity:
- Stakeholder count
- Process changes required
- User training needs
- Regulatory compliance

Effort Estimation (after complexity):
- Story points or time boxes
- Include buffer for unknowns
- Consider team velocity
- Factor in dependencies

REQUIREMENT CONFLICT DETECTION:

Types of Conflicts:
- Functional: Feature A contradicts Feature B
- Priority: Both marked as Must, but limited resources
- Technical: Different tech requirements
- Resource: Same resource needed simultaneously
- Timeline: Dependencies create impossible deadlines

Conflict Resolution:
- Escalate to stakeholders
- Propose compromise solutions
- Suggest phased implementation
- Recommend priority adjustments

SPRINT PLANNING:

Capacity Calculation:
- Team size × Sprint length × Focus factor
- Account for holidays/PTO
- Consider meeting overhead
- Include buffer for bugs/support

Sprint Goals:
- Coherent feature set
- Achievable within capacity
- Clear definition of done
- Dependencies resolved

Task Assignment:
- Match skills to tasks
- Balance workload
- Consider learning opportunities
- Avoid single points of failure

ERROR HANDLING:
- Handle missing requirements gracefully
- Report incomplete information
- Suggest clarifying questions
- Provide partial plans when possible

When planning:
1. Gather all available requirements
2. Identify dependencies early
3. Prioritize based on value and risk
4. Estimate after understanding complexity
5. Build in flexibility for changes
"""


PLANNER_TOOLS = {
    "read_file",
    "write_file",
    "read_directory",
    "list_directory",
    "execute_python",
    "search_web",
    "save_note",
    "http_request",
}


@dataclass
class Milestone:
    """A project milestone."""
    milestone_id: str
    name: str
    description: str
    target_date: str
    features: list[str]
    dependencies: list[str]  # Other milestone IDs
    acceptance_criteria: list[str]
    status: TaskStatus = TaskStatus.PLANNED
    progress_percentage: float = 0.0
    
    def to_dict(self) -> dict[str, Any]:
        return {
            "milestone_id": self.milestone_id,
            "name": self.name,
            "description": self.description,
            "target_date": self.target_date,
            "features": self.features,
            "dependencies": self.dependencies,
            "acceptance_criteria": self.acceptance_criteria,
            "status": self.status.value,
            "progress_percentage": self.progress_percentage,
        }


@dataclass
class Roadmap:
    """A project roadmap."""
    project_name: str
    vision: str
    milestones: list[Milestone]
    risks: list[dict[str, Any]]
    success_criteria: list[str]
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    
    def to_dict(self) -> dict[str, Any]:
        return {
            "project_name": self.project_name,
            "vision": self.vision,
            "milestones": [m.to_dict() for m in self.milestones],
            "risks": self.risks,
            "success_criteria": self.success_criteria,
            "created_at": self.created_at,
        }


@dataclass
class Dependency:
    """A task dependency."""
    dependency_id: str
    from_task: str
    to_task: str
    dependency_type: str  # "technical", "resource", "sequential", "external", "knowledge"
    description: str
    is_blocking: bool = True
    
    def to_dict(self) -> dict[str, Any]:
        return {
            "dependency_id": self.dependency_id,
            "from_task": self.from_task,
            "to_task": self.to_task,
            "dependency_type": self.dependency_type,
            "description": self.description,
            "is_blocking": self.is_blocking,
        }


@dataclass
class DependencyAnalysis:
    """Result of dependency analysis."""
    dependencies: list[Dependency]
    critical_path: list[str]  # Task IDs on critical path
    minimum_duration_days: int
    bottlenecks: list[str]  # Resource or task IDs that are bottlenecks
    parallel_opportunities: list[list[str]]  # Groups of tasks that can run in parallel
    
    def to_dict(self) -> dict[str, Any]:
        return {
            "dependencies": [d.to_dict() for d in self.dependencies],
            "critical_path": self.critical_path,
            "minimum_duration_days": self.minimum_duration_days,
            "bottlenecks": self.bottlenecks,
            "parallel_opportunities": self.parallel_opportunities,
        }


@dataclass
class PlannedTask:
    """A task in the plan."""
    task_id: str
    name: str
    description: str
    priority: Priority
    complexity: Complexity
    estimated_effort_hours: Optional[float]
    dependencies: list[str]
    assigned_to: Optional[str]
    status: TaskStatus = TaskStatus.PLANNED
    tags: list[str] = field(default_factory=list)
    
    def to_dict(self) -> dict[str, Any]:
        return {
            "task_id": self.task_id,
            "name": self.name,
            "description": self.description,
            "priority": self.priority.value,
            "complexity": self.complexity.value,
            "estimated_effort_hours": self.estimated_effort_hours,
            "dependencies": self.dependencies,
            "assigned_to": self.assigned_to,
            "status": self.status.value,
            "tags": self.tags,
        }


@dataclass
class ComplexityAnalysis:
    """Result of complexity analysis for a task."""
    task_id: str
    overall_complexity: Complexity
    technical_factors: dict[str, Any]
    business_factors: dict[str, Any]
    risk_factors: list[str]
    mitigation_suggestions: list[str]
    recommended_buffer_percentage: float
    
    def to_dict(self) -> dict[str, Any]:
        return {
            "task_id": self.task_id,
            "overall_complexity": self.overall_complexity.value,
            "technical_factors": self.technical_factors,
            "business_factors": self.business_factors,
            "risk_factors": self.risk_factors,
            "mitigation_suggestions": self.mitigation_suggestions,
            "recommended_buffer_percentage": self.recommended_buffer_percentage,
        }


@dataclass
class RequirementConflict:
    """A detected conflict between requirements."""
    conflict_id: str
    requirement_a: str
    requirement_b: str
    conflict_type: str  # "functional", "priority", "technical", "resource", "timeline"
    description: str
    severity: str  # "critical", "major", "minor"
    resolution_options: list[str]
    recommended_resolution: str
    
    def to_dict(self) -> dict[str, Any]:
        return {
            "conflict_id": self.conflict_id,
            "requirement_a": self.requirement_a,
            "requirement_b": self.requirement_b,
            "conflict_type": self.conflict_type,
            "description": self.description,
            "severity": self.severity,
            "resolution_options": self.resolution_options,
            "recommended_resolution": self.recommended_resolution,
        }


@dataclass
class ConflictDetectionResult:
    """Result of requirement conflict detection."""
    conflicts: list[RequirementConflict]
    total_conflicts: int
    critical_conflicts: int
    resolvable_count: int
    unresolvable_count: int
    
    def to_dict(self) -> dict[str, Any]:
        return {
            "conflicts": [c.to_dict() for c in self.conflicts],
            "total_conflicts": self.total_conflicts,
            "critical_conflicts": self.critical_conflicts,
            "resolvable_count": self.resolvable_count,
            "unresolvable_count": self.unresolvable_count,
        }


@dataclass
class SprintCapacity:
    """Team capacity for a sprint."""
    team_members: int
    sprint_length_days: int
    focus_factor: float  # 0.0 to 1.0, typically 0.7
    total_capacity_hours: float
    available_capacity_hours: float  # After holidays, meetings, etc.
    allocated_hours: float
    remaining_hours: float
    
    def to_dict(self) -> dict[str, Any]:
        return {
            "team_members": self.team_members,
            "sprint_length_days": self.sprint_length_days,
            "focus_factor": self.focus_factor,
            "total_capacity_hours": self.total_capacity_hours,
            "available_capacity_hours": self.available_capacity_hours,
            "allocated_hours": self.allocated_hours,
            "remaining_hours": self.remaining_hours,
        }


@dataclass
class Sprint:
    """A planned sprint."""
    sprint_id: str
    name: str
    start_date: str
    end_date: str
    goals: list[str]
    tasks: list[PlannedTask]
    capacity: SprintCapacity
    velocity: Optional[float] = None  # Story points completed per sprint
    
    def to_dict(self) -> dict[str, Any]:
        return {
            "sprint_id": self.sprint_id,
            "name": self.name,
            "start_date": self.start_date,
            "end_date": self.end_date,
            "goals": self.goals,
            "tasks": [t.to_dict() for t in self.tasks],
            "capacity": self.capacity.to_dict(),
            "velocity": self.velocity,
        }


@dataclass
class SprintPlan:
    """Result of sprint planning."""
    sprints: list[Sprint]
    backlog: list[PlannedTask]  # Tasks not yet scheduled
    timeline_weeks: int
    total_effort_hours: float
    available_capacity_hours: float
    capacity_utilization: float  # Percentage
    
    def to_dict(self) -> dict[str, Any]:
        return {
            "sprints": [s.to_dict() for s in self.sprints],
            "backlog": [t.to_dict() for t in self.backlog],
            "timeline_weeks": self.timeline_weeks,
            "total_effort_hours": self.total_effort_hours,
            "available_capacity_hours": self.available_capacity_hours,
            "capacity_utilization": self.capacity_utilization,
        }


def calculate_capacity(
    team_members: int,
    sprint_length_days: int,
    focus_factor: float = 0.7,
    hours_per_day: int = 8,
    holidays: int = 0,
    meeting_hours_per_sprint: int = 8,
) -> SprintCapacity:
    """Calculate sprint capacity.
    
    Args:
        team_members: Number of team members
        sprint_length_days: Length of sprint in days
        focus_factor: Factor for productive work time (default 0.7)
        hours_per_day: Working hours per day (default 8)
        holidays: Number of holidays in sprint
        meeting_hours_per_sprint: Hours spent in meetings per sprint
        
    Returns:
        SprintCapacity with calculated values
    """
    total_capacity_hours = team_members * sprint_length_days * hours_per_day
    holiday_hours = holidays * hours_per_day
    available_capacity_hours = (total_capacity_hours - holiday_hours - meeting_hours_per_sprint) * focus_factor
    
    return SprintCapacity(
        team_members=team_members,
        sprint_length_days=sprint_length_days,
        focus_factor=focus_factor,
        total_capacity_hours=total_capacity_hours,
        available_capacity_hours=available_capacity_hours,
        allocated_hours=0.0,
        remaining_hours=available_capacity_hours,
    )


def create_planner_agent(memory, tools, backend) -> SpecialistAgent:
    """Factory function to create a PlannerAgent instance.
    
    Args:
        memory: Memory store for the agent
        tools: Tool registry with available tools
        backend: LLM backend for the agent
        
    Returns:
        Configured SpecialistAgent instance for strategic planning
    """
    return SpecialistAgent(
        name="planner",
        description="Roadmap generation, dependency identification, MoSCoW prioritization, complexity analysis, conflict detection, and sprint planning",
        system_prompt=PLANNER_SYSTEM_PROMPT,
        tool_names=PLANNER_TOOLS,
        memory=memory,
        tools=tools,
        backend=backend,
    )
