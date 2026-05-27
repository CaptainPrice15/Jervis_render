"""Agent output validation with schema checking and quality assurance."""
from __future__ import annotations

from enum import Enum


class ValidationSeverity(str, Enum):
    """Severity levels for validation issues in agent outputs.
    
    Used to categorize validation problems by their impact on output quality
    and usability.
    
    Attributes:
        ERROR: Critical issues that make output invalid or unusable.
               Requires correction before output can be used.
        WARNING: Non-critical issues that should be reviewed but don't
                 prevent output from being used.
        INFO: Informational findings that don't require any action but
              may be useful for debugging or optimization.
    """
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"

from dataclasses import dataclass, field
from typing import Any, Optional
import ast
import json
import re


@dataclass
class ValidationResult:
    """Result of validating agent output.
    
    Contains the validation status, any errors or warnings found,
    confidence in the output quality, and metadata about the validation.
    
    Attributes:
        is_valid: Whether the output passed validation.
        errors: List of error messages describing validation failures.
        warnings: List of non-critical issues found during validation.
        confidence: Confidence score in the output quality (0.0 to 1.0).
        metadata: Additional metadata from the validation process.
    
    Requirements: 22.1, 22.2, 22.3
    """
    
    is_valid: bool
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    confidence: float = 1.0
    metadata: dict[str, Any] = field(default_factory=dict)
    
    def __post_init__(self) -> None:
        """Validate confidence is in valid range."""
        if not 0.0 <= self.confidence <= 1.0:
            raise ValueError(f"confidence must be between 0.0 and 1.0, got {self.confidence}")
    
    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary representation."""
        return {
            "is_valid": self.is_valid,
            "errors": self.errors,
            "warnings": self.warnings,
            "confidence": self.confidence,
            "metadata": self.metadata,
        }


class OutputValidator:
    """Validates agent outputs against schemas and quality standards.
    
    Provides comprehensive validation including schema checking,
    syntax verification, hallucination detection, and content policy.
    
    Requirements: 22.1, 22.2, 22.3, 22.4, 22.5, 22.6
    """
    
    # Patterns that may indicate hallucination
    HALLUCINATION_PATTERNS = [
        r"\bI (?:cannot|can't|am unable to) verify\b",
        r"\bto the best of my knowledge\b",
        r"\bI believe\b",
        r"\bprobably\b",
        r"\bpossibly\b",
        r"\bI'm not sure\b",
    ]
    
    def __init__(self) -> None:
        """Initialize the output validator."""
        self._validation_log: dict[str, list[ValidationResult]] = {}
    
    def validate(
        self,
        output: Any,
        expected_schema: Optional[dict] = None
    ) -> ValidationResult:
        """Validate output against optional schema.
        
        Performs comprehensive validation including type checking,
        schema validation if provided, and quality checks.
        
        Args:
            output: The output to validate.
            expected_schema: Optional JSON schema to validate against.
            
        Returns:
            ValidationResult with validation status and details.
        """
        errors: list[str] = []
        warnings: list[str] = []
        metadata: dict[str, Any] = {"output_type": type(output).__name__}
        
        # Schema validation if provided
        if expected_schema:
            schema_errors = self.check_schema(output, expected_schema)
            errors.extend(schema_errors)
        
        # Type-specific validation
        if isinstance(output, str):
            # Check for empty output
            if not output.strip():
                errors.append("Output is empty or contains only whitespace")
            
            # Detect hallucination indicators
            hallucination_score = self.detect_hallucination(output, {})
            if hallucination_score > 0.5:
                warnings.append(f"Potential hallucination detected (score: {hallucination_score:.2f})")
            
            metadata["length"] = len(output)
            metadata["hallucination_score"] = hallucination_score
        
        # Calculate confidence
        confidence = 1.0
        if errors:
            confidence -= 0.3 * len(errors)
        if warnings:
            confidence -= 0.1 * len(warnings)
        confidence = max(0.0, min(1.0, confidence))
        
        result = ValidationResult(
            is_valid=len(errors) == 0,
            errors=errors,
            warnings=warnings,
            confidence=confidence,
            metadata=metadata,
        )
        
        return result
    
    def check_schema(
        self,
        output: Any,
        schema: dict
    ) -> list[str]:
        """Check output against a JSON schema.
        
        Validates that the output conforms to the expected schema
        structure and types.
        
        Args:
            output: The output to check.
            schema: JSON schema to validate against.
            
        Returns:
            List of schema validation error messages.
        """
        errors: list[str] = []
        
        # Check type
        if "type" in schema:
            expected_type = schema["type"]
            type_mapping = {
                "string": str,
                "number": (int, float),
                "integer": int,
                "boolean": bool,
                "array": list,
                "object": dict,
            }
            
            expected_python_type = type_mapping.get(expected_type)
            if expected_python_type and not isinstance(output, expected_python_type):
                errors.append(f"Expected type '{expected_type}', got '{type(output).__name__}'")
        
        # Check required fields for objects
        if isinstance(output, dict) and "required" in schema:
            for field_name in schema["required"]:
                if field_name not in output:
                    errors.append(f"Missing required field: '{field_name}'")
        
        # Check properties for objects
        if isinstance(output, dict) and "properties" in schema:
            for prop_name, prop_schema in schema["properties"].items():
                if prop_name in output:
                    prop_errors = self.check_schema(output[prop_name], prop_schema)
                    for err in prop_errors:
                        errors.append(f"In '{prop_name}': {err}")
        
        # Check items for arrays
        if isinstance(output, list) and "items" in schema:
            for i, item in enumerate(output):
                item_errors = self.check_schema(item, schema["items"])
                for err in item_errors:
                    errors.append(f"At index {i}: {err}")
        
        return errors
    
    def verify_syntax(
        self,
        code: str,
        language: str = "python"
    ) -> list[str]:
        """Verify code syntax.
        
        Parses code to check for syntax errors.
        
        Args:
            code: The code string to verify.
            language: Programming language (currently supports "python", "json").
            
        Returns:
            List of syntax error messages.
        """
        errors: list[str] = []
        
        if language == "python":
            try:
                ast.parse(code)
            except SyntaxError as e:
                errors.append(f"Python syntax error at line {e.lineno}: {e.msg}")
        
        elif language == "json":
            try:
                json.loads(code)
            except json.JSONDecodeError as e:
                errors.append(f"JSON syntax error at line {e.lineno}: {e.msg}")
        
        return errors
    
    def detect_hallucination(
        self,
        output: str,
        context: dict[str, Any]
    ) -> float:
        """Detect potential hallucination in output.
        
        Analyzes output text for indicators of hallucinated or
        unverified information.
        
        Args:
            output: The output text to analyze.
            context: Additional context for analysis.
            
        Returns:
            Hallucination probability score (0.0 to 1.0).
        """
        if not output:
            return 0.0
        
        score = 0.0
        output_lower = output.lower()
        
        # Check for uncertainty patterns
        for pattern in self.HALLUCINATION_PATTERNS:
            matches = re.findall(pattern, output_lower, re.IGNORECASE)
            if matches:
                score += 0.15 * len(matches)
        
        # Check for made-up citations or references
        citation_pattern = r"\[\d+\]|\(et al\.?\)|according to \w+"
        citations = re.findall(citation_pattern, output_lower)
        score += 0.1 * len(citations)
        
        # Check for specific but unverifiable claims
        number_pattern = r"\b\d+(?:\.\d+)?%?\b"
        numbers = re.findall(number_pattern, output)
        if len(numbers) > 5:
            score += 0.1
        
        return min(1.0, score)
    
    async def request_regeneration(
        self,
        agent_id: str,
        original_task: str,
        issues: list[str]
    ) -> str:
        """Request output regeneration from agent.
        
        Requests the agent to regenerate output addressing the
        identified issues.
        
        Args:
            agent_id: ID of the agent to request regeneration from.
            original_task: The original task description.
            issues: List of issues to address in regeneration.
            
        Returns:
            Regenerated output (placeholder - requires integration).
        """
        # This is a placeholder - in real implementation, this would
        # send a message to the agent via the communication bus
        return ""
    
    def apply_content_policy(
        self,
        output: str
    ) -> tuple[str, list[str]]:
        """Apply content policy filtering.
        
        Filters output for content policy violations and flags
        problematic content.
        
        Args:
            output: The output to filter.
            
        Returns:
            Tuple of (filtered_output, list of policy flags).
        """
        flags: list[str] = []
        filtered = output
        
        # Check for potentially harmful content patterns
        harmful_patterns = [
            (r"\bpassword\s*[:=]\s*\S+", "Potential credential exposure"),
            (r"\bapi[_-]?key\s*[:=]\s*\S+", "Potential API key exposure"),
            (r"\bsecret\s*[:=]\s*\S+", "Potential secret exposure"),
        ]
        
        for pattern, message in harmful_patterns:
            if re.search(pattern, output, re.IGNORECASE):
                flags.append(message)
                # Redact the sensitive content
                filtered = re.sub(pattern, "[REDACTED]", filtered, flags=re.IGNORECASE)
        
        return filtered, flags
    
    def log_validation(
        self,
        agent_id: str,
        result: ValidationResult
    ) -> None:
        """Log validation result for an agent.
        
        Args:
            agent_id: ID of the agent whose output was validated.
            result: The ValidationResult to log.
        """
        if agent_id not in self._validation_log:
            self._validation_log[agent_id] = []
        
        self._validation_log[agent_id].append(result)
    
    def get_validation_history(
        self,
        agent_id: str
    ) -> list[ValidationResult]:
        """Get validation history for an agent.
        
        Args:
            agent_id: ID of the agent.
            
        Returns:
            List of ValidationResult instances for the agent.
        """
        return self._validation_log.get(agent_id, []).copy()

