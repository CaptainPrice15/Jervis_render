"""Failure pattern recognition components for agent failure analysis.

This module provides failure categorization and pattern recognition for the Jervis
multi-agent system. It enables proactive identification and avoidance of failure patterns.

Requirements: 21.2
"""
from __future__ import annotations

from enum import Enum


class FailureCategory(str, Enum):
    """Categories for classifying agent failures.
    
    Represents the different types of failures that can occur during agent task
    execution, enabling appropriate handling and avoidance strategies.
    
    Category descriptions:
    - RESOURCE: Failures due to insufficient or unavailable system resources
      (CPU, memory, API rate limits, network bandwidth).
    - LOGIC: Failures due to errors in agent logic, reasoning, or decision-making
      (incorrect tool selection, invalid state transitions, bad assumptions).
    - EXTERNAL: Failures caused by external services or dependencies
      (API outages, network errors, third-party service failures).
    - CONFIGURATION: Failures due to misconfiguration or invalid settings
      (missing credentials, invalid parameters, environment issues).
    
    Requirements: 21.2
    """
    
    RESOURCE = "resource"
    """Failures related to system resource constraints or unavailability.
    Examples: Memory exhaustion, CPU throttling, API rate limits, disk full."""
    
    LOGIC = "logic"
    """Failures caused by errors in agent reasoning or internal logic.
    Examples: Invalid tool selection, incorrect state transitions, reasoning errors."""
    
    EXTERNAL = "external"
    """Failures caused by external services or dependencies.
    Examples: API outages, network connectivity issues, third-party service errors."""
    
    CONFIGURATION = "configuration"
    """Failures due to misconfiguration or invalid settings.
    Examples: Missing credentials, invalid parameters, environment setup issues."""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional
import hashlib
import logging


@dataclass
class FailurePattern:
    """A recognized failure pattern.
    
    Represents a recurring failure pattern that has been identified
    through analysis of multiple failure occurrences.
    
    Attributes:
        pattern_id: Unique identifier for this pattern.
        category: Category of failure (RESOURCE, LOGIC, EXTERNAL, CONFIGURATION).
        description: Human-readable description of the pattern.
        conditions: Conditions under which this failure occurs.
        frequency: Number of times this pattern has been observed.
        last_occurrence: When this pattern was last observed.
        avoidance_rules: List of rules to prevent this failure.
    
    Requirements: 21.3, 21.4
    """
    
    pattern_id: str
    category: FailureCategory
    description: str
    conditions: dict[str, Any] = field(default_factory=dict)
    frequency: int = 1
    last_occurrence: datetime = field(default_factory=datetime.now)
    avoidance_rules: list[str] = field(default_factory=list)
    
    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary representation."""
        return {
            "pattern_id": self.pattern_id,
            "category": self.category.value,
            "description": self.description,
            "conditions": self.conditions,
            "frequency": self.frequency,
            "last_occurrence": self.last_occurrence.isoformat(),
            "avoidance_rules": self.avoidance_rules,
        }


@dataclass
class FailureContext:
    """Context of a failure occurrence.
    
    Captures the complete context surrounding a failure event,
    including the agent state and recent tool calls.
    
    Attributes:
        agent_id: ID of the agent that experienced the failure.
        task: The task being executed when the failure occurred.
        error: The error message or exception.
        timestamp: When the failure occurred.
        state: Agent state at the time of failure.
        tool_calls: List of tool calls made before the failure.
    
    Requirements: 21.1
    """
    
    agent_id: str
    task: str
    error: str
    timestamp: datetime = field(default_factory=datetime.now)
    state: dict[str, Any] = field(default_factory=dict)
    tool_calls: list[str] = field(default_factory=list)
    
    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary representation."""
        return {
            "agent_id": self.agent_id,
            "task": self.task,
            "error": self.error,
            "timestamp": self.timestamp.isoformat(),
            "state": self.state,
            "tool_calls": self.tool_calls,
        }


class FailurePatternRecognizer:
    """Recognizes and learns from failure patterns.
    
    Analyzes failure occurrences to identify patterns, generate
    avoidance rules, and provide preventive measures.
    
    Attributes:
        ESCALATION_THRESHOLD: Number of occurrences before escalation (default 3).
    
    Requirements: 21.1, 21.3, 21.4, 21.5, 21.6
    """
    
    ESCALATION_THRESHOLD: int = 3
    
    def __init__(self) -> None:
        """Initialize the failure pattern recognizer."""
        self._patterns: dict[str, FailurePattern] = {}
        self._occurrence_history: list[FailureContext] = []
        self._knowledge_base: dict[FailureCategory, list[FailurePattern]] = {
            cat: [] for cat in FailureCategory
        }
        self._logger = logging.getLogger(__name__)
    
    async def analyze_failure(
        self,
        context: FailureContext
    ) -> Optional[FailurePattern]:
        """Analyze a failure to identify or update patterns.
        
        Examines the failure context to determine if it matches
        an existing pattern or represents a new pattern.
        
        Args:
            context: The failure context to analyze.
            
        Returns:
            Matching or newly created FailurePattern, or None if cannot analyze.
        """
        self._occurrence_history.append(context)
        
        # Categorize the failure
        category = self.categorize_failure(context.error, context.state)
        
        # Generate pattern signature
        signature = self._generate_pattern_signature(context)
        
        # Check for existing pattern
        if signature in self._patterns:
            pattern = self._patterns[signature]
            pattern.frequency += 1
            pattern.last_occurrence = context.timestamp
            
            # Check if escalation is needed
            if pattern.frequency >= self.ESCALATION_THRESHOLD:
                await self.escalate_to_user(pattern)
            
            return pattern
        
        # Create new pattern
        pattern = FailurePattern(
            pattern_id=signature,
            category=category,
            description=self._generate_description(context),
            conditions=self._extract_conditions(context),
            frequency=1,
            last_occurrence=context.timestamp,
            avoidance_rules=[],
        )
        
        # Generate avoidance rule
        rule = self.generate_avoidance_rule(pattern)
        if rule:
            pattern.avoidance_rules.append(rule)
        
        self._patterns[signature] = pattern
        self._knowledge_base[category].append(pattern)
        
        return pattern
    
    def categorize_failure(
        self,
        error: str,
        context: dict[str, Any]
    ) -> FailureCategory:
        """Categorize a failure based on error and context.
        
        Determines the appropriate category for a failure based
        on error message patterns and context indicators.
        
        Args:
            error: The error message.
            context: Context information about the failure.
            
        Returns:
            The appropriate FailureCategory.
        """
        error_lower = error.lower()
        
        # Resource failures
        resource_indicators = [
            "memory", "cpu", "disk", "timeout", "rate limit",
            "quota", "capacity", "resource", "oom", "out of memory"
        ]
        if any(ind in error_lower for ind in resource_indicators):
            return FailureCategory.RESOURCE
        
        # External failures
        external_indicators = [
            "api", "network", "connection", "unavailable", "503", "502",
            "external", "service", "upstream", "timeout"
        ]
        if any(ind in error_lower for ind in external_indicators):
            return FailureCategory.EXTERNAL
        
        # Configuration failures
        config_indicators = [
            "config", "credential", "authentication", "authorization",
            "permission", "invalid", "missing", "not found", "setup"
        ]
        if any(ind in error_lower for ind in config_indicators):
            return FailureCategory.CONFIGURATION
        
        # Default to logic failures
        return FailureCategory.LOGIC
    
    def generate_avoidance_rule(
        self,
        pattern: FailurePattern
    ) -> Optional[str]:
        """Generate an avoidance rule for a pattern.
        
        Creates a human-readable rule for avoiding this type of failure.
        
        Args:
            pattern: The failure pattern to generate a rule for.
            
        Returns:
            Avoidance rule string, or None if cannot generate.
        """
        category = pattern.category
        
        if category == FailureCategory.RESOURCE:
            return f"Monitor resource usage before {pattern.description}"
        elif category == FailureCategory.EXTERNAL:
            return f"Implement retry logic for {pattern.description}"
        elif category == FailureCategory.CONFIGURATION:
            return f"Validate configuration before {pattern.description}"
        elif category == FailureCategory.LOGIC:
            return f"Add validation checks for {pattern.description}"
        
        return None
    
    def check_alert_condition(
        self,
        context: FailureContext
    ) -> bool:
        """Check if a failure should trigger an alert.
        
        Determines if the failure occurrence meets criteria
        for alerting users or supervisors.
        
        Args:
            context: The failure context to check.
            
        Returns:
            True if alert should be triggered, False otherwise.
        """
        # Check for critical error patterns
        critical_indicators = ["security", "breach", "unauthorized", "corruption"]
        if any(ind in context.error.lower() for ind in critical_indicators):
            return True
        
        # Check for repeated failures from same agent
        recent_failures = [
            f for f in self._occurrence_history
            if f.agent_id == context.agent_id
            and (context.timestamp - f.timestamp).total_seconds() < 3600
        ]
        
        if len(recent_failures) >= self.ESCALATION_THRESHOLD:
            return True
        
        return False
    
    async def escalate_to_user(
        self,
        pattern: FailurePattern
    ) -> None:
        """Escalate a recurring failure pattern to user attention.
        
        Logs the escalation for handling by the supervisor or user.
        
        Args:
            pattern: The pattern to escalate.
        """
        self._logger.warning(
            f"Failure pattern escalation: {pattern.pattern_id} "
            f"occurred {pattern.frequency} times. "
            f"Category: {pattern.category.value}. "
            f"Description: {pattern.description}"
        )
    
    def get_preventive_measures(
        self,
        pattern: FailurePattern
    ) -> list[str]:
        """Get preventive measures for a failure pattern.
        
        Returns a list of recommended actions to prevent this failure.
        
        Args:
            pattern: The failure pattern.
            
        Returns:
            List of preventive measure recommendations.
        """
        measures: list[str] = []
        
        # Add avoidance rules
        measures.extend(pattern.avoidance_rules)
        
        # Add category-specific measures
        if pattern.category == FailureCategory.RESOURCE:
            measures.extend([
                "Monitor resource utilization before task execution",
                "Implement graceful degradation under resource pressure",
                "Set appropriate resource limits and quotas",
            ])
        elif pattern.category == FailureCategory.EXTERNAL:
            measures.extend([
                "Implement exponential backoff for retries",
                "Use circuit breaker pattern for external calls",
                "Have fallback mechanisms for critical external dependencies",
            ])
        elif pattern.category == FailureCategory.CONFIGURATION:
            measures.extend([
                "Validate configuration at startup",
                "Use environment validation checks",
                "Implement configuration hot-reloading",
            ])
        elif pattern.category == FailureCategory.LOGIC:
            measures.extend([
                "Add input validation and sanitization",
                "Implement comprehensive error handling",
                "Use defensive programming practices",
            ])
        
        return measures
    
    def query_knowledge_base(
        self,
        category: FailureCategory
    ) -> list[FailurePattern]:
        """Query the knowledge base for patterns by category.
        
        Args:
            category: The category to query.
            
        Returns:
            List of FailurePattern instances in the category.
        """
        return self._knowledge_base.get(category, []).copy()
    
    def _generate_pattern_signature(self, context: FailureContext) -> str:
        """Generate a unique signature for a failure pattern.
        
        Args:
            context: The failure context.
            
        Returns:
            Unique signature string.
        """
        # Create signature from error patterns
        error_hash = hashlib.md5(context.error.encode()).hexdigest()[:8]
        category = self.categorize_failure(context.error, context.state)
        return f"{category.value}_{error_hash}"
    
    def _generate_description(self, context: FailureContext) -> str:
        """Generate a description for a failure pattern.
        
        Args:
            context: The failure context.
            
        Returns:
            Human-readable description.
        """
        # Extract key phrases from error
        error_parts = context.error.split(".")[:2]
        return " ".join(error_parts) if error_parts else context.error[:100]
    
    def _extract_conditions(self, context: FailureContext) -> dict[str, Any]:
        """Extract conditions under which a failure occurred.
        
        Args:
            context: The failure context.
            
        Returns:
            Dictionary of condition metadata.
        """
        return {
            "task_type": context.task[:50] if context.task else "",
            "state_keys": list(context.state.keys()),
            "tool_calls": context.tool_calls[-5:] if context.tool_calls else [],
        }

