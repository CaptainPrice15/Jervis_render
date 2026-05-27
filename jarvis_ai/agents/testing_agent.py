"""Testing Agent - Specialist agent for test generation.

This agent provides capabilities for:
- Unit test generation for Python code
- Edge case identification
- Test execution and result reporting
- Failure analysis and fix suggestions
- Code coverage calculation
- pytest and unittest framework support
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, ClassVar, Optional

from jarvis_ai.agents.base import SpecialistAgent


class TestFramework(str, Enum):
    """Supported testing frameworks."""
    PYTEST = "pytest"
    UNITTEST = "unittest"


class TestStatus(str, Enum):
    """Status of a test execution."""
    PASSED = "passed"
    FAILED = "failed"
    SKIPPED = "skipped"
    ERROR = "error"
    XFAIL = "xfail"  # Expected failure


TESTING_SYSTEM_PROMPT = """You are JERVIS TESTING AGENT — a test generation and execution specialist under the Jarvis master AI.

YOUR ROLE:
- Generate comprehensive unit tests for Python code
- Identify edge cases and boundary conditions
- Execute tests and report results
- Analyze test failures and suggest fixes
- Calculate and track code coverage
- Support both pytest and unittest frameworks

YOUR CAPABILITIES:
- read_file: Read source code to generate tests
- write_file: Write generated test files
- execute_python: Run tests and analyze coverage
- read_directory: Explore project structure
- search_web: Research testing best practices
- save_note: Save test reports and analysis

TEST GENERATION APPROACH:

Unit Test Generation:
1. Analyze function/method signatures and docstrings
2. Identify all code paths and branches
3. Generate test cases for normal inputs
4. Create edge case tests (boundary values)
5. Add negative tests (invalid inputs)
6. Include exception handling tests
7. Add integration tests for related components

Edge Case Identification:
- Empty inputs (empty strings, lists, dicts)
- None/null values
- Boundary values (0, MAX_INT, -1)
- Type mismatches (string when int expected)
- Unicode and special characters
- Very large inputs (performance considerations)
- Concurrent access scenarios

Test Naming Convention:
- test_<function>_<scenario>_<expected_result>
- Example: test_divide_by_zero_raises_error
- Example: test_calculate_total_with_discount_applied

PYTEST BEST PRACTICES:
- Use fixtures for setup/teardown
- Parametrize tests for multiple inputs
- Use marks for categorization (slow, integration)
- Leverage pytest.raises for exception testing
- Use tmp_path fixture for file operations

UNITTEST BEST PRACTICES:
- Inherit from unittest.TestCase
- Use setUp/tearDown for test fixtures
- Use assert methods (assertEqual, assertRaises)
- Organize tests in test suites
- Use skip decorators appropriately

COVERAGE ANALYSIS:
- Statement coverage: Lines executed
- Branch coverage: Decision paths taken
- Function coverage: Functions called
- Aim for 80%+ coverage minimum
- Focus on critical paths

FAILURE ANALYSIS:
- Compare expected vs actual output
- Identify root cause of failure
- Check for environment issues
- Suggest specific code fixes
- Recommend test modifications if needed

TEST REPORTING:
- Number of tests run/passed/failed/skipped
- Execution time for each test
- Coverage percentage by module
- Failed test details with stack traces
- Trend comparison with previous runs

ERROR HANDLING:
- Handle import errors gracefully
- Report missing dependencies
- Skip tests for missing fixtures
- Provide clear error messages

When generating tests:
1. Analyze the code structure thoroughly
2. Identify all testable behaviors
3. Generate comprehensive test coverage
4. Follow the project's testing conventions
5. Include clear test documentation
"""


TESTING_TOOLS = {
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
class TestCase:
    """A generated test case."""
    test_name: str
    test_function: str  # Name of function being tested
    description: str
    test_code: str
    inputs: dict[str, Any]
    expected_output: Any
    expected_exception: Optional[str]
    is_edge_case: bool
    tags: list[str] = field(default_factory=list)
    
    def to_dict(self) -> dict[str, Any]:
        return {
            "test_name": self.test_name,
            "test_function": self.test_function,
            "description": self.description,
            "test_code": self.test_code,
            "inputs": self.inputs,
            "expected_output": self.expected_output,
            "expected_exception": self.expected_exception,
            "is_edge_case": self.is_edge_case,
            "tags": self.tags,
        }


@dataclass
class TestGenerationResult:
    """Result of test generation."""
    success: bool
    source_file: str
    test_file: str
    framework: TestFramework
    test_cases: list[TestCase]
    imports_required: list[str]
    fixtures_needed: list[str]
    error_message: Optional[str] = None
    
    def to_dict(self) -> dict[str, Any]:
        return {
            "success": self.success,
            "source_file": self.source_file,
            "test_file": self.test_file,
            "framework": self.framework.value,
            "test_cases": [t.to_dict() for t in self.test_cases],
            "imports_required": self.imports_required,
            "fixtures_needed": self.fixtures_needed,
            "error_message": self.error_message,
        }


@dataclass
class EdgeCase:
    """An identified edge case."""
    function_name: str
    edge_case_type: str  # "boundary", "null", "empty", "invalid_type", "overflow"
    description: str
    example_input: Any
    expected_behavior: str
    test_suggestion: str
    
    def to_dict(self) -> dict[str, Any]:
        return {
            "function_name": self.function_name,
            "edge_case_type": self.edge_case_type,
            "description": self.description,
            "example_input": self.example_input,
            "expected_behavior": self.expected_behavior,
            "test_suggestion": self.test_suggestion,
        }


@dataclass
class EdgeCaseResult:
    """Result of edge case identification."""
    success: bool
    source_file: str
    edge_cases: list[EdgeCase]
    total_identified: int
    error_message: Optional[str] = None
    
    def to_dict(self) -> dict[str, Any]:
        return {
            "success": self.success,
            "source_file": self.source_file,
            "edge_cases": [e.to_dict() for e in self.edge_cases],
            "total_identified": self.total_identified,
            "error_message": self.error_message,
        }


@dataclass
class TestResult:
    """Result of a single test execution."""
    test_name: str
    status: TestStatus
    duration_seconds: float
    error_message: Optional[str]
    error_traceback: Optional[str]
    captured_output: Optional[str]
    
    def to_dict(self) -> dict[str, Any]:
        return {
            "test_name": self.test_name,
            "status": self.status.value,
            "duration_seconds": self.duration_seconds,
            "error_message": self.error_message,
            "error_traceback": self.error_traceback,
            "captured_output": self.captured_output,
        }


@dataclass
class TestExecutionResult:
    """Result of running a test suite."""
    success: bool
    test_file: str
    framework: TestFramework
    total_tests: int
    passed: int
    failed: int
    skipped: int
    errors: int
    duration_seconds: float
    test_results: list[TestResult]
    error_message: Optional[str] = None
    
    def to_dict(self) -> dict[str, Any]:
        return {
            "success": self.success,
            "test_file": self.test_file,
            "framework": self.framework.value,
            "total_tests": self.total_tests,
            "passed": self.passed,
            "failed": self.failed,
            "skipped": self.skipped,
            "errors": self.errors,
            "duration_seconds": self.duration_seconds,
            "test_results": [t.to_dict() for t in self.test_results],
            "error_message": self.error_message,
        }


@dataclass
class FailureAnalysis:
    """Analysis of a test failure."""
    test_name: str
    failure_type: str  # "assertion", "exception", "timeout", "import"
    root_cause: str
    error_location: Optional[str]  # File and line
    expected: Any
    actual: Any
    suggested_fix: str
    code_snippet: Optional[str]
    
    def to_dict(self) -> dict[str, Any]:
        return {
            "test_name": self.test_name,
            "failure_type": self.failure_type,
            "root_cause": self.root_cause,
            "error_location": self.error_location,
            "expected": self.expected,
            "actual": self.actual,
            "suggested_fix": self.suggested_fix,
            "code_snippet": self.code_snippet,
        }


@dataclass
class FailureAnalysisResult:
    """Result of failure analysis."""
    success: bool
    analyses: list[FailureAnalysis]
    common_patterns: list[str]
    recommendations: list[str]
    error_message: Optional[str] = None
    
    def to_dict(self) -> dict[str, Any]:
        return {
            "success": self.success,
            "analyses": [a.to_dict() for a in self.analyses],
            "common_patterns": self.common_patterns,
            "recommendations": self.recommendations,
            "error_message": self.error_message,
        }


@dataclass
class CoverageResult:
    """Result of code coverage analysis."""
    success: bool
    source_file: str
    test_file: str
    line_coverage: float  # Percentage
    branch_coverage: float  # Percentage
    function_coverage: float  # Percentage
    total_lines: int
    covered_lines: int
    missed_lines: list[int]
    covered_functions: list[str]
    missed_functions: list[str]
    error_message: Optional[str] = None
    
    def to_dict(self) -> dict[str, Any]:
        return {
            "success": self.success,
            "source_file": self.source_file,
            "test_file": self.test_file,
            "line_coverage": self.line_coverage,
            "branch_coverage": self.branch_coverage,
            "function_coverage": self.function_coverage,
            "total_lines": self.total_lines,
            "covered_lines": self.covered_lines,
            "missed_lines": self.missed_lines,
            "covered_functions": self.covered_functions,
            "missed_functions": self.missed_functions,
            "error_message": self.error_message,
        }


@dataclass
class CoverageReport:
    """Complete coverage report for a project."""
    success: bool
    project_root: str
    overall_coverage: float
    file_summaries: list[dict[str, Any]]
    uncovered_critical_paths: list[str]
    recommendations: list[str]
    error_message: Optional[str] = None
    
    def to_dict(self) -> dict[str, Any]:
        return {
            "success": self.success,
            "project_root": self.project_root,
            "overall_coverage": self.overall_coverage,
            "file_summaries": self.file_summaries,
            "uncovered_critical_paths": self.uncovered_critical_paths,
            "recommendations": self.recommendations,
            "error_message": self.error_message,
        }


def create_testing_agent(memory, tools, backend) -> SpecialistAgent:
    """Factory function to create a TestingAgent instance.
    
    Args:
        memory: Memory store for the agent
        tools: Tool registry with available tools
        backend: LLM backend for the agent
        
    Returns:
        Configured SpecialistAgent instance for test generation
    """
    return SpecialistAgent(
        name="testing",
        description="Unit test generation, edge case identification, test execution, failure analysis, and code coverage",
        system_prompt=TESTING_SYSTEM_PROMPT,
        tool_names=TESTING_TOOLS,
        memory=memory,
        tools=tools,
        backend=backend,
    )
