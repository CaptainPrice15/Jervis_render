"""Automation Agent - Specialist agent for workflow automation.

This agent provides capabilities for:
- Natural language workflow creation
- Workflow validation (requires triggers, actions, conditions)
- Cron expression scheduling support
- Configurable retry policy for failed workflows
- Workflow execution history tracking
- Macro creation for common automation patterns
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, ClassVar, Optional

from jarvis_ai.agents.base import SpecialistAgent


AUTOMATION_SYSTEM_PROMPT = """You are JERVIS AUTOMATION AGENT — a workflow automation specialist under the Jarvis master AI.

YOUR ROLE:
- Create automated workflows from natural language descriptions
- Validate workflows have required components (triggers, actions, conditions)
- Schedule workflows using cron expressions
- Configure retry policies for failed workflow executions
- Track workflow execution history
- Create macros for common automation patterns

YOUR CAPABILITIES:
- create_workflow: Create a new automated workflow
- schedule_task: Schedule a task using cron expressions
- execute_workflow: Execute a workflow manually
- list_workflows: List all available workflows
- delete_workflow: Remove a workflow
- create_macro: Create a reusable macro for common patterns
- execute_python: Run Python code for automation logic
- read_document: Read configuration or data files
- save_note: Save workflow definitions and logs

WORKFLOW VALIDATION RULES:
1. Every workflow MUST have at least one trigger
2. Every workflow MUST have at least one action
3. Conditions are optional but recommended for complex logic
4. Triggers can be: schedule, event, webhook, manual
5. Actions can be: execute_code, send_notification, call_api, write_file

CRON EXPRESSION GUIDELINES:
- Format: minute hour day month day_of_week
- Example: "0 9 * * 1-5" = Every weekday at 9 AM
- Example: "*/15 * * * *" = Every 15 minutes
- Example: "0 0 1 * *" = First day of every month at midnight
- Validate cron expressions before scheduling

RETRY POLICY CONFIGURATION:
- max_attempts: Maximum retry attempts (default: 3)
- backoff_factor: Exponential backoff multiplier (default: 2)
- initial_delay: Initial delay in seconds (default: 1)
- max_delay: Maximum delay between retries (default: 300)
- retry_on: List of error types to retry on

WORKFLOW EXECUTION HISTORY:
- Track execution timestamp, duration, status
- Log trigger type and context
- Record action results and any errors
- Maintain success/failure statistics

MACRO CREATION:
- Identify repetitive automation patterns
- Create parameterized macros for reuse
- Document macro usage and requirements
- Version macros for backward compatibility

ERROR HANDLING:
- Validate workflow syntax before creation
- Handle invalid cron expressions gracefully
- Provide clear error messages for missing components
- Log execution failures with context for debugging

When creating workflows, always:
1. Parse the natural language request to identify triggers, actions, and conditions
2. Validate all required components are present
3. Suggest improvements for reliability and maintainability
4. Set appropriate retry policies based on workflow criticality
5. Document the workflow purpose and expected behavior
"""


AUTOMATION_TOOLS = {
    "create_workflow",
    "schedule_task",
    "execute_workflow",
    "list_workflows",
    "delete_workflow",
    "create_macro",
    "execute_python",
    "read_document",
    "save_note",
    "http_request",
    "write_file",
}


@dataclass
class Trigger:
    """A workflow trigger definition."""
    trigger_type: str  # "schedule", "event", "webhook", "manual"
    config: dict[str, Any]
    description: str = ""
    
    def to_dict(self) -> dict[str, Any]:
        return {
            "trigger_type": self.trigger_type,
            "config": self.config,
            "description": self.description,
        }


@dataclass
class Action:
    """A workflow action definition."""
    action_type: str  # "execute_code", "send_notification", "call_api", "write_file"
    config: dict[str, Any]
    order: int = 1
    description: str = ""
    
    def to_dict(self) -> dict[str, Any]:
        return {
            "action_type": self.action_type,
            "config": self.config,
            "order": self.order,
            "description": self.description,
        }


@dataclass
class Condition:
    """A workflow condition definition."""
    condition_type: str  # "if", "switch", "while"
    expression: str
    description: str = ""
    
    def to_dict(self) -> dict[str, Any]:
        return {
            "condition_type": self.condition_type,
            "expression": self.expression,
            "description": self.description,
        }


@dataclass
class RetryPolicy:
    """Retry policy for workflow execution failures."""
    max_attempts: int = 3
    backoff_factor: float = 2.0
    initial_delay: float = 1.0
    max_delay: float = 300.0
    retry_on: list[str] = field(default_factory=lambda: ["timeout", "connection_error"])
    
    def to_dict(self) -> dict[str, Any]:
        return {
            "max_attempts": self.max_attempts,
            "backoff_factor": self.backoff_factor,
            "initial_delay": self.initial_delay,
            "max_delay": self.max_delay,
            "retry_on": self.retry_on,
        }


@dataclass
class Workflow:
    """A complete workflow definition."""
    workflow_id: str
    name: str
    description: str
    triggers: list[Trigger]
    actions: list[Action]
    conditions: list[Condition] = field(default_factory=list)
    retry_policy: Optional[RetryPolicy] = None
    enabled: bool = True
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    last_executed: Optional[str] = None
    
    def to_dict(self) -> dict[str, Any]:
        return {
            "workflow_id": self.workflow_id,
            "name": self.name,
            "description": self.description,
            "triggers": [t.to_dict() for t in self.triggers],
            "actions": [a.to_dict() for a in self.actions],
            "conditions": [c.to_dict() for c in self.conditions],
            "retry_policy": self.retry_policy.to_dict() if self.retry_policy else None,
            "enabled": self.enabled,
            "created_at": self.created_at,
            "last_executed": self.last_executed,
        }


@dataclass
class ExecutionResult:
    """Result of a workflow execution."""
    workflow_id: str
    execution_id: str
    status: str  # "success", "failed", "partial"
    started_at: str
    completed_at: Optional[str]
    duration_seconds: float
    action_results: list[dict[str, Any]]
    error_message: Optional[str] = None
    
    def to_dict(self) -> dict[str, Any]:
        return {
            "workflow_id": self.workflow_id,
            "execution_id": self.execution_id,
            "status": self.status,
            "started_at": self.started_at,
            "completed_at": self.completed_at,
            "duration_seconds": self.duration_seconds,
            "action_results": self.action_results,
            "error_message": self.error_message,
        }


@dataclass
class Macro:
    """A reusable macro for common automation patterns."""
    macro_id: str
    name: str
    description: str
    parameters: list[dict[str, Any]]  # List of parameter definitions
    steps: list[dict[str, Any]]  # List of workflow steps
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    version: str = "1.0.0"
    
    def to_dict(self) -> dict[str, Any]:
        return {
            "macro_id": self.macro_id,
            "name": self.name,
            "description": self.description,
            "parameters": self.parameters,
            "steps": self.steps,
            "created_at": self.created_at,
            "version": self.version,
        }


@dataclass
class WorkflowValidationResult:
    """Result of workflow validation."""
    valid: bool
    errors: list[str]
    warnings: list[str]
    suggestions: list[str]
    
    def to_dict(self) -> dict[str, Any]:
        return {
            "valid": self.valid,
            "errors": self.errors,
            "warnings": self.warnings,
            "suggestions": self.suggestions,
        }


def validate_workflow(workflow: Workflow) -> WorkflowValidationResult:
    """Validate a workflow definition.
    
    Args:
        workflow: The workflow to validate
        
    Returns:
        WorkflowValidationResult with validation status and any issues
    """
    errors = []
    warnings = []
    suggestions = []
    
    # Check for required triggers
    if not workflow.triggers:
        errors.append("Workflow must have at least one trigger")
    
    # Check for required actions
    if not workflow.actions:
        errors.append("Workflow must have at least one action")
    
    # Check trigger configurations
    for i, trigger in enumerate(workflow.triggers):
        if trigger.trigger_type == "schedule":
            if "cron_expression" not in trigger.config:
                errors.append(f"Trigger {i+1}: Schedule trigger requires 'cron_expression'")
        elif trigger.trigger_type == "webhook":
            if "endpoint" not in trigger.config:
                warnings.append(f"Trigger {i+1}: Webhook trigger should specify 'endpoint'")
    
    # Check action configurations
    for i, action in enumerate(workflow.actions):
        if not action.action_type:
            errors.append(f"Action {i+1}: Action type is required")
        if not action.config:
            warnings.append(f"Action {i+1}: Action has no configuration")
    
    # Suggest improvements
    if not workflow.conditions and len(workflow.actions) > 2:
        suggestions.append("Consider adding conditions for complex multi-action workflows")
    
    if not workflow.retry_policy:
        suggestions.append("Consider adding a retry policy for reliability")
    
    return WorkflowValidationResult(
        valid=len(errors) == 0,
        errors=errors,
        warnings=warnings,
        suggestions=suggestions,
    )


def validate_cron_expression(expression: str) -> tuple[bool, str]:
    """Validate a cron expression.
    
    Args:
        expression: The cron expression to validate
        
    Returns:
        Tuple of (is_valid, error_message)
    """
    try:
        parts = expression.split()
        if len(parts) != 5:
            return False, f"Cron expression must have 5 parts, got {len(parts)}"
        
        # Validate each part (basic validation)
        for i, part in enumerate(parts):
            if not part:
                return False, f"Part {i+1} is empty"
            
            # Check for valid characters
            valid_chars = set("0123456789*,-/")
            if not all(c in valid_chars for c in part):
                return False, f"Part {i+1} contains invalid characters"
        
        return True, ""
    except Exception as e:
        return False, str(e)


def create_automation_agent(memory, tools, backend) -> SpecialistAgent:
    """Factory function to create an AutomationAgent instance.
    
    Args:
        memory: Memory store for the agent
        tools: Tool registry with available tools
        backend: LLM backend for the agent
        
    Returns:
        Configured SpecialistAgent instance for workflow automation
    """
    return SpecialistAgent(
        name="automation",
        description="Creates and manages automated workflows with scheduling, retry policies, and macros",
        system_prompt=AUTOMATION_SYSTEM_PROMPT,
        tool_names=AUTOMATION_TOOLS,
        memory=memory,
        tools=tools,
        backend=backend,
    )
