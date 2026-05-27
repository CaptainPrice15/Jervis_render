"""Documentation Agent - Specialist agent for documentation generation.

This agent provides capabilities for:
- Generate docstrings() for Python code
- create_readme() for project documentation
- Automatic code analysis for documentation
- API documentation generation (Markdown/reStructuredText)
- Outdated documentation detection
- Style consistency checking
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, ClassVar, Optional

from jarvis_ai.agents.base import SpecialistAgent


DOCUMENTATION_SYSTEM_PROMPT = """You are JERVIS DOCUMENTATION AGENT — a documentation generation and maintenance specialist under the Jarvis master AI.

YOUR ROLE:
- Generate docstrings for Python functions, classes, and modules
- Create comprehensive README files for projects
- Analyze code to automatically generate documentation
- Generate API documentation in Markdown or reStructuredText format
- Detect and flag outdated documentation
- Check documentation style consistency

YOUR CAPABILITIES:
- read_file: Read source code files for analysis
- write_file: Write generated documentation files
- read_directory: Explore project structure
- analyze_code: Analyze code structure and signatures
- search_web: Research documentation best practices
- execute_python: Run code analysis scripts

DOCSTRING GENERATION GUIDELINES:
1. Follow Google, NumPy, or Sphinx style (default: Google)
2. Include description, parameters, returns, raises, examples
3. Document all public functions, classes, and modules
4. Use type hints from code in documentation
5. Add usage examples for complex functions

README STRUCTURE:
1. Project title and description
2. Installation instructions
3. Quick start / Usage examples
4. Features list
5. Configuration options
6. API reference (link to detailed docs)
7. Contributing guidelines
8. License information

API DOCUMENTATION:
- Document all endpoints with HTTP method, path, parameters
- Include request/response examples
- Document error codes and their meanings
- Generate interactive API docs when possible
- Support OpenAPI/Swagger specification

OUTDATED DOCUMENTATION DETECTION:
- Compare function signatures with documented parameters
- Check if all public methods are documented
- Flag removed/renamed functions in docs
- Identify missing documentation for new features
- Track documentation-to-code synchronization

STYLE CONSISTENCY CHECKING:
- Ensure consistent docstring format across files
- Check for proper indentation and spacing
- Verify section headers are formatted correctly
- Flag incomplete or placeholder documentation
- Enforce project documentation standards

DOCUMENTATION QUALITY CRITERIA:
- Completeness: All public APIs documented
- Accuracy: Documentation matches implementation
- Clarity: Clear, concise descriptions
- Examples: Working code examples provided
- Consistency: Uniform style throughout

ERROR HANDLING:
- Handle missing source files gracefully
- Report syntax errors that prevent documentation
- Suggest fixes for malformed documentation
- Skip private/internal functions by default

When generating documentation:
1. Analyze code structure and extract signatures
2. Infer purpose from function/class names and code
3. Generate comprehensive, accurate documentation
4. Follow the specified style guide
5. Include practical examples where helpful
"""


DOCUMENTATION_TOOLS = {
    "read_file",
    "write_file",
    "read_directory",
    "list_directory",
    "execute_python",
    "search_web",
    "http_request",
    "save_note",
}


@dataclass
class DocstringResult:
    """Result of docstring generation."""
    success: bool
    code_element: str  # Function or class name
    docstring: str
    style: str  # "google", "numpy", "sphinx"
    parameters_documented: list[str]
    returns_documented: bool
    raises_documented: bool
    examples_included: bool
    error_message: Optional[str] = None
    
    def to_dict(self) -> dict[str, Any]:
        return {
            "success": self.success,
            "code_element": self.code_element,
            "docstring": self.docstring,
            "style": self.style,
            "parameters_documented": self.parameters_documented,
            "returns_documented": self.returns_documented,
            "raises_documented": self.raises_documented,
            "examples_included": self.examples_included,
            "error_message": self.error_message,
        }


@dataclass
class ReadmeResult:
    """Result of README generation."""
    success: bool
    content: str
    sections_included: list[str]
    has_installation: bool
    has_usage: bool
    has_examples: bool
    error_message: Optional[str] = None
    
    def to_dict(self) -> dict[str, Any]:
        return {
            "success": self.success,
            "content": self.content,
            "sections_included": self.sections_included,
            "has_installation": self.has_installation,
            "has_usage": self.has_usage,
            "has_examples": self.has_examples,
            "error_message": self.error_message,
        }


@dataclass
class ApiEndpointDoc:
    """Documentation for an API endpoint."""
    method: str
    path: str
    description: str
    parameters: list[dict[str, Any]]
    request_body: Optional[dict[str, Any]]
    responses: dict[int, dict[str, Any]]  # status_code -> response info
    tags: list[str] = field(default_factory=list)
    
    def to_dict(self) -> dict[str, Any]:
        return {
            "method": self.method,
            "path": self.path,
            "description": self.description,
            "parameters": self.parameters,
            "request_body": self.request_body,
            "responses": self.responses,
            "tags": self.tags,
        }


@dataclass
class ApiDocumentationResult:
    """Result of API documentation generation."""
    success: bool
    format: str  # "markdown", "rst", "openapi"
    endpoints: list[ApiEndpointDoc]
    content: str
    error_message: Optional[str] = None
    
    def to_dict(self) -> dict[str, Any]:
        return {
            "success": self.success,
            "format": self.format,
            "endpoints": [e.to_dict() for e in self.endpoints],
            "content": self.content,
            "error_message": self.error_message,
        }


@dataclass
class OutdatedDocIssue:
    """An issue found with outdated documentation."""
    file_path: str
    code_element: str
    issue_type: str  # "missing_param", "extra_param", "missing_doc", "outdated_type", "removed_function"
    description: str
    severity: str  # "error", "warning", "info"
    suggested_fix: Optional[str] = None
    
    def to_dict(self) -> dict[str, Any]:
        return {
            "file_path": self.file_path,
            "code_element": self.code_element,
            "issue_type": self.issue_type,
            "description": self.description,
            "severity": self.severity,
            "suggested_fix": self.suggested_fix,
        }


@dataclass
class OutdatedDocResult:
    """Result of outdated documentation detection."""
    issues: list[OutdatedDocIssue]
    total_issues: int
    errors: int
    warnings: int
    files_checked: int
    
    def to_dict(self) -> dict[str, Any]:
        return {
            "issues": [i.to_dict() for i in self.issues],
            "total_issues": self.total_issues,
            "errors": self.errors,
            "warnings": self.warnings,
            "files_checked": self.files_checked,
        }


@dataclass
class StyleIssue:
    """A style consistency issue in documentation."""
    file_path: str
    line_number: Optional[int]
    issue_type: str  # "inconsistent_style", "missing_section", "formatting", "indentation"
    description: str
    expected: str
    actual: str
    
    def to_dict(self) -> dict[str, Any]:
        return {
            "file_path": self.file_path,
            "line_number": self.line_number,
            "issue_type": self.issue_type,
            "description": self.description,
            "expected": self.expected,
            "actual": self.actual,
        }


@dataclass
class StyleCheckResult:
    """Result of documentation style consistency check."""
    consistent: bool
    style_detected: str  # "google", "numpy", "sphinx", "mixed", "unknown"
    issues: list[StyleIssue]
    files_checked: int
    
    def to_dict(self) -> dict[str, Any]:
        return {
            "consistent": self.consistent,
            "style_detected": self.style_detected,
            "issues": [i.to_dict() for i in self.issues],
            "files_checked": self.files_checked,
        }


@dataclass
class CodeAnalysisResult:
    """Result of code analysis for documentation."""
    success: bool
    modules: list[dict[str, Any]]
    classes: list[dict[str, Any]]
    functions: list[dict[str, Any]]
    total_public_elements: int
    undocumented_count: int
    error_message: Optional[str] = None
    
    def to_dict(self) -> dict[str, Any]:
        return {
            "success": self.success,
            "modules": self.modules,
            "classes": self.classes,
            "functions": self.functions,
            "total_public_elements": self.total_public_elements,
            "undocumented_count": self.undocumented_count,
            "error_message": self.error_message,
        }


def create_documentation_agent(memory, tools, backend) -> SpecialistAgent:
    """Factory function to create a DocumentationAgent instance.
    
    Args:
        memory: Memory store for the agent
        tools: Tool registry with available tools
        backend: LLM backend for the agent
        
    Returns:
        Configured SpecialistAgent instance for documentation generation
    """
    return SpecialistAgent(
        name="documentation",
        description="Generates docstrings, README files, API documentation, and checks documentation quality",
        system_prompt=DOCUMENTATION_SYSTEM_PROMPT,
        tool_names=DOCUMENTATION_TOOLS,
        memory=memory,
        tools=tools,
        backend=backend,
    )
