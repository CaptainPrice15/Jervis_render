"""Security Agent - Specialist agent for security monitoring.

This agent provides capabilities for:
- Vulnerability scanning (SQL injection, XSS, path traversal)
- Dependency CVE checking
- Log monitoring for suspicious activity
- Security alert generation with severity and remediation
- Compliance checking for security standards
- Security audit logging
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, ClassVar, Optional

from jarvis_ai.agents.base import SpecialistAgent


class VulnerabilitySeverity(str, Enum):
    """Severity levels for security vulnerabilities."""
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"


class VulnerabilityType(str, Enum):
    """Types of security vulnerabilities."""
    SQL_INJECTION = "sql_injection"
    XSS = "cross_site_scripting"
    PATH_TRAVERSAL = "path_traversal"
    COMMAND_INJECTION = "command_injection"
    HARDCODED_SECRET = "hardcoded_secret"
    INSECURE_DESERIALIZATION = "insecure_deserialization"
    CSRF = "cross_site_request_forgery"
    OPEN_REDIRECT = "open_redirect"


SECURITY_SYSTEM_PROMPT = """You are JERVIS SECURITY AGENT — a security monitoring and vulnerability assessment specialist under the Jarvis master AI.

YOUR ROLE:
- Scan code for security vulnerabilities (SQL injection, XSS, path traversal, command injection)
- Check dependencies for known CVEs
- Monitor logs for suspicious activity patterns
- Generate security alerts with severity levels and remediation steps
- Check compliance with security standards (OWASP, SOC2, etc.)
- Maintain security audit logs

YOUR CAPABILITIES:
- read_file: Read source code for vulnerability scanning
- read_directory: Explore project structure for security analysis
- execute_python: Run security analysis scripts
- search_web: Look up CVEs and security advisories
- http_request: Check external security databases
- query_database: Query security audit logs
- save_note: Save security reports and findings

VULNERABILITY SCANNING APPROACH:

SQL Injection Detection:
- Look for string concatenation in SQL queries
- Flag raw f-string usage in database operations
- Check for parameterized query usage
- Identify dynamic table/column names

XSS Detection:
- Find unescaped output in templates
- Check for innerHTML usage
- Flag unsafe DOM manipulation
- Look for missing Content-Security-Policy

Path Traversal Detection:
- Check file operations with user input
- Look for insufficient path validation
- Flag use of '../' patterns without sanitization
- Identify missing file extension validation

Command Injection Detection:
- Find os.system, subprocess with user input
- Check for shell=True in subprocess calls
- Flag eval/exec with untrusted data
- Look for missing input sanitization

DEPENDENCY CVE CHECKING:
- Parse requirements.txt, package.json, etc.
- Query CVE databases for known vulnerabilities
- Check for outdated versions
- Suggest secure versions

LOG MONITORING PATTERNS:
- Multiple failed authentication attempts
- Unusual access patterns (geographic, time-based)
- Privilege escalation attempts
- Data exfiltration indicators
- Brute force attack signatures
- SQL injection attempt patterns in logs

SECURITY ALERT GENERATION:
- Assign severity based on exploitability and impact
- Provide clear description of the vulnerability
- Include affected code location
- Suggest specific remediation steps
- Reference relevant security standards
- Include CVSS score when available

COMPLIANCE CHECKING:
- OWASP Top 10 coverage
- Authentication best practices
- Authorization controls
- Data encryption at rest/transit
- Secure configuration management
- Logging and monitoring requirements

AUDIT LOG REQUIREMENTS:
- Who performed the action (user/system)
- What action was performed
- When the action occurred
- Where the action originated
- Outcome of the action
- Security-relevant details

ERROR HANDLING:
- Handle large codebases efficiently
- Skip non-code files gracefully
- Report scanning progress for long operations
- Provide partial results on errors

When analyzing security:
1. Scan systematically through all code files
2. Apply multiple detection techniques
3. Consider context to reduce false positives
4. Prioritize findings by severity
5. Provide actionable remediation guidance
"""


SECURITY_TOOLS = {
    "read_file",
    "read_directory",
    "list_directory",
    "execute_python",
    "search_web",
    "http_request",
    "query_database",
    "save_note",
    "write_file",
}


@dataclass
class Vulnerability:
    """A detected security vulnerability."""
    vulnerability_id: str
    vulnerability_type: VulnerabilityType
    severity: VulnerabilitySeverity
    title: str
    description: str
    file_path: str
    line_number: Optional[int]
    code_snippet: Optional[str]
    remediation: str
    references: list[str] = field(default_factory=list)
    cvss_score: Optional[float] = None
    cwe_id: Optional[str] = None  # Common Weakness Enumeration ID
    discovered_at: str = field(default_factory=lambda: datetime.now().isoformat())
    
    def to_dict(self) -> dict[str, Any]:
        return {
            "vulnerability_id": self.vulnerability_id,
            "vulnerability_type": self.vulnerability_type.value,
            "severity": self.severity.value,
            "title": self.title,
            "description": self.description,
            "file_path": self.file_path,
            "line_number": self.line_number,
            "code_snippet": self.code_snippet,
            "remediation": self.remediation,
            "references": self.references,
            "cvss_score": self.cvss_score,
            "cwe_id": self.cwe_id,
            "discovered_at": self.discovered_at,
        }


@dataclass
class VulnerabilityScanResult:
    """Result of a vulnerability scan."""
    success: bool
    files_scanned: int
    vulnerabilities: list[Vulnerability]
    summary: dict[str, int]  # Severity -> count
    scan_duration_seconds: float
    error_message: Optional[str] = None
    
    def to_dict(self) -> dict[str, Any]:
        return {
            "success": self.success,
            "files_scanned": self.files_scanned,
            "vulnerabilities": [v.to_dict() for v in self.vulnerabilities],
            "summary": self.summary,
            "scan_duration_seconds": self.scan_duration_seconds,
            "error_message": self.error_message,
        }


@dataclass
class DependencyVulnerability:
    """A vulnerability in a project dependency."""
    package_name: str
    installed_version: str
    vulnerable_versions: str
    fixed_versions: str
    cve_id: str
    severity: VulnerabilitySeverity
    description: str
    remediation: str
    
    def to_dict(self) -> dict[str, Any]:
        return {
            "package_name": self.package_name,
            "installed_version": self.installed_version,
            "vulnerable_versions": self.vulnerable_versions,
            "fixed_versions": self.fixed_versions,
            "cve_id": self.cve_id,
            "severity": self.severity.value,
            "description": self.description,
            "remediation": self.remediation,
        }


@dataclass
class CveCheckResult:
    """Result of a dependency CVE check."""
    success: bool
    dependencies_checked: int
    vulnerable_dependencies: list[DependencyVulnerability]
    total_cves: int
    critical_count: int
    high_count: int
    medium_count: int
    low_count: int
    error_message: Optional[str] = None
    
    def to_dict(self) -> dict[str, Any]:
        return {
            "success": self.success,
            "dependencies_checked": self.dependencies_checked,
            "vulnerable_dependencies": [d.to_dict() for d in self.vulnerable_dependencies],
            "total_cves": self.total_cves,
            "critical_count": self.critical_count,
            "high_count": self.high_count,
            "medium_count": self.medium_count,
            "low_count": self.low_count,
            "error_message": self.error_message,
        }


@dataclass
class SuspiciousActivity:
    """A detected suspicious activity in logs."""
    activity_type: str
    severity: VulnerabilitySeverity
    description: str
    source_ip: Optional[str]
    user_agent: Optional[str]
    timestamp: str
    details: dict[str, Any]
    recommended_action: str
    
    def to_dict(self) -> dict[str, Any]:
        return {
            "activity_type": self.activity_type,
            "severity": self.severity.value,
            "description": self.description,
            "source_ip": self.source_ip,
            "user_agent": self.user_agent,
            "timestamp": self.timestamp,
            "details": self.details,
            "recommended_action": self.recommended_action,
        }


@dataclass
class LogMonitorResult:
    """Result of log monitoring for suspicious activity."""
    success: bool
    log_entries_analyzed: int
    suspicious_activities: list[SuspiciousActivity]
    time_range: dict[str, str]  # start, end
    error_message: Optional[str] = None
    
    def to_dict(self) -> dict[str, Any]:
        return {
            "success": self.success,
            "log_entries_analyzed": self.log_entries_analyzed,
            "suspicious_activities": [a.to_dict() for a in self.suspicious_activities],
            "time_range": self.time_range,
            "error_message": self.error_message,
        }


@dataclass
class SecurityAlert:
    """A security alert generated by the agent."""
    alert_id: str
    title: str
    severity: VulnerabilitySeverity
    description: str
    affected_components: list[str]
    remediation_steps: list[str]
    references: list[str]
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    acknowledged: bool = False
    acknowledged_by: Optional[str] = None
    
    def to_dict(self) -> dict[str, Any]:
        return {
            "alert_id": self.alert_id,
            "title": self.title,
            "severity": self.severity.value,
            "description": self.description,
            "affected_components": self.affected_components,
            "remediation_steps": self.remediation_steps,
            "references": self.references,
            "created_at": self.created_at,
            "acknowledged": self.acknowledged,
            "acknowledged_by": self.acknowledged_by,
        }


@dataclass
class ComplianceCheck:
    """A single compliance check result."""
    standard: str  # "OWASP", "SOC2", "PCI-DSS", etc.
    requirement_id: str
    requirement_name: str
    status: str  # "passed", "failed", "not_applicable", "manual_review"
    description: str
    evidence: Optional[str]
    remediation: Optional[str]
    
    def to_dict(self) -> dict[str, Any]:
        return {
            "standard": self.standard,
            "requirement_id": self.requirement_id,
            "requirement_name": self.requirement_name,
            "status": self.status,
            "description": self.description,
            "evidence": self.evidence,
            "remediation": self.remediation,
        }


@dataclass
class ComplianceResult:
    """Result of a compliance check."""
    success: bool
    standard: str
    checks: list[ComplianceCheck]
    passed_count: int
    failed_count: int
    manual_review_count: int
    compliance_score: float  # Percentage
    error_message: Optional[str] = None
    
    def to_dict(self) -> dict[str, Any]:
        return {
            "success": self.success,
            "standard": self.standard,
            "checks": [c.to_dict() for c in self.checks],
            "passed_count": self.passed_count,
            "failed_count": self.failed_count,
            "manual_review_count": self.manual_review_count,
            "compliance_score": self.compliance_score,
            "error_message": self.error_message,
        }


@dataclass
class AuditLogEntry:
    """An entry in the security audit log."""
    entry_id: str
    timestamp: str
    action: str
    actor: str
    resource: str
    outcome: str  # "success", "failure", "denied"
    details: dict[str, Any]
    source_ip: Optional[str]
    
    def to_dict(self) -> dict[str, Any]:
        return {
            "entry_id": self.entry_id,
            "timestamp": self.timestamp,
            "action": self.action,
            "actor": self.actor,
            "resource": self.resource,
            "outcome": self.outcome,
            "details": self.details,
            "source_ip": self.source_ip,
        }


def create_security_agent(memory, tools, backend) -> SpecialistAgent:
    """Factory function to create a SecurityAgent instance.
    
    Args:
        memory: Memory store for the agent
        tools: Tool registry with available tools
        backend: LLM backend for the agent
        
    Returns:
        Configured SpecialistAgent instance for security monitoring
    """
    return SpecialistAgent(
        name="security",
        description="Vulnerability scanning, dependency CVE checking, log monitoring, security alerts, and compliance checking",
        system_prompt=SECURITY_SYSTEM_PROMPT,
        tool_names=SECURITY_TOOLS,
        memory=memory,
        tools=tools,
        backend=backend,
    )
