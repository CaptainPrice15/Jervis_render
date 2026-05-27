"""Dynamic tool capability negotiation for agents."""
from __future__ import annotations
from jarvis_ai.system_logger import trace_class

import re
from dataclasses import dataclass, field
from typing import Any, Optional, TYPE_CHECKING

if TYPE_CHECKING:
    from jarvis_ai.interfaces.tools import IToolRegistry


# Tool categories and their risk levels
TOOL_CATEGORIES = {
    "safe": {
        "current_time", "get_weather", "web_search", "fetch_url", "read_file",
        "list_files", "read_notes", "read_document", "list_db_tables", "get_db_schema",
        "get_system_info", "list_processes", "take_screenshot", "describe_screen",
        "current_time", "get_environment_info",
    },
    "moderate": {
        "write_file", "copy_file", "move_file", "execute_python", "query_database",
        "http_request", "copy_to_clipboard", "read_clipboard", "send_notification",
        "generate_text", "deep_research", "analyze_image",
    },
    "elevated": {
        "run_shell", "delete_file", "kill_process", "create_tool", "remove_tool",
        "click_on_screen", "type_text", "press_key",
    },
    "restricted": {
        # Tools requiring explicit approval
    },
}

# Role-based default tool sets
ROLE_TOOL_SETS = {
    "researcher": {
        "web_search", "fetch_url", "deep_research", "read_document", "read_file",
        "current_time", "get_weather", "list_files", "analyze_image",
    },
    "coder": {
        "read_file", "write_file", "list_files", "execute_python", "create_tool",
        "query_database", "get_db_schema", "list_db_tables", "web_search",
        "copy_file", "move_file",
    },
    "analyst": {
        "execute_python", "query_database", "get_db_schema", "list_db_tables",
        "read_document", "read_file", "list_files", "web_search",
    },
    "writer": {
        "read_file", "write_file", "list_files", "web_search", "fetch_url",
        "read_document", "copy_to_clipboard", "generate_text",
    },
    "automation": {
        "run_shell", "click_on_screen", "type_text", "press_key", "take_screenshot",
        "describe_screen", "list_processes", "kill_process", "send_notification",
        "read_file", "write_file",
    },
    "generalist": {
        "web_search", "fetch_url", "read_file", "write_file", "list_files",
        "execute_python", "current_time", "get_weather", "read_notes", "save_note",
    },
    "system": {
        "run_shell", "list_processes", "kill_process", "get_system_info",
        "get_environment_info", "send_notification", "take_screenshot",
        "click_on_screen", "type_text", "press_key", "read_file", "write_file",
    },
}

# Task keywords to required tools mapping
TASK_TOOL_REQUIREMENTS = {
    r"\bsearch\b|\bresearch\b|\blook up\b|\bfind\b": {"web_search", "fetch_url"},
    r"\bwrite\b|\bcreate\b.*\bfile\b|\bsave\b": {"write_file"},
    r"\bread\b|\bopen\b|\bshow\b": {"read_file", "list_files"},
    r"\bexecute\b|\brun\b.*\bcode\b|\bpython\b": {"execute_python"},
    r"\bquery\b|\bdatabase\b|\bsql\b": {"query_database", "get_db_schema"},
    r"\bshell\b|\bcommand\b|\bterminal\b": {"run_shell"},
    r"\bclick\b|\bpress\b|\btype\b|\bautomate\b": {"click_on_screen", "type_text", "press_key"},
    r"\banalyze\b|\bdata\b|\bplot\b": {"execute_python", "read_file"},
    r"\bemail\b|\bmail\b": {"send_email", "get_emails"},
    r"\bcalendar\b|\bevent\b|\bmeeting\b": {"get_calendar_events", "create_calendar_event"},
}


@dataclass
@trace_class
class ToolRequest:
    """A request for tool access."""
    agent_name: str
    role: str
    task: str
    requested_tools: set[str]
    required_tools: set[str]
    optional_tools: set[str]
    needs_elevation: bool
    reason: str


@dataclass
@trace_class
class ToolGrant:
    """Granted tools with conditions."""
    tools: set[str]
    elevated_tools: set[str]
    conditions: dict[str, Any] = field(default_factory=dict)
    expires_seconds: Optional[float] = None


@trace_class
class ToolNegotiator:
    """Dynamic tool negotiation based on task requirements."""
    
    def __init__(
        self,
        tools: "IToolRegistry",
        default_role: str = "generalist",
        require_elevation_approval: bool = True,
    ):
        self.tools = tools
        self.default_role = default_role
        self.require_elevation_approval = require_elevation_approval
        
        # Track active grants
        self._grants: dict[str, ToolGrant] = {}  # agent_name -> grant
    
    def _analyze_requirements(self, task: str) -> set[str]:
        """Analyze task to determine required tools."""
        task_lower = task.lower()
        required = set()
        
        for pattern, tools in TASK_TOOL_REQUIREMENTS.items():
            if re.search(pattern, task_lower):
                required.update(tools)
        
        return required
    
    def _get_allowed_tools(self, role: str) -> set[str]:
        """Get allowed tools for a role."""
        return ROLE_TOOL_SETS.get(role, ROLE_TOOL_SETS["generalist"]).copy()
    
    def _classify_tools(self, tools: set[str]) -> dict[str, set[str]]:
        """Classify tools by risk level."""
        classified = {"safe": set(), "moderate": set(), "elevated": set(), "restricted": set()}
        
        for tool in tools:
            for level, tool_set in TOOL_CATEGORIES.items():
                if tool in tool_set:
                    classified[level].add(tool)
                    break
        
        return classified
    
    def negotiate_tools(
        self,
        agent_name: str,
        role: str,
        task: str,
        additional_tools: Optional[set[str]] = None,
    ) -> ToolGrant:
        """Negotiate tool access for an agent task."""
        # Get base allowed tools for role
        allowed = self._get_allowed_tools(role)
        
        # Analyze task requirements
        required = self._analyze_requirements(task)
        
        # Merge with additional requests
        if additional_tools:
            required.update(additional_tools)
        
        # Determine what's allowed vs needs elevation
        approved = allowed & required
        needs_elevation = required - allowed
        
        # Classify elevated tools
        elevated_approved = set()
        elevated_denied = set()
        
        if needs_elevation:
            classified = self._classify_tools(needs_elevation)
            
            # Safe and moderate can be auto-approved for specific task
            elevated_approved.update(classified["safe"])
            elevated_approved.update(classified["moderate"])
            
            # Elevated tools require explicit approval
            if classified["elevated"]:
                if not self.require_elevation_approval:
                    elevated_approved.update(classified["elevated"])
                # else: will need explicit approval via request_elevation
            
            # Restricted always denied
            elevated_denied.update(classified["restricted"])
        
        # Final tool set
        final_tools = approved | elevated_approved
        
        # Register grant
        grant = ToolGrant(
            tools=final_tools,
            elevated_tools=elevated_approved,
            conditions={"task": task[:200]},
            expires_seconds=300.0,  # 5 minutes
        )
        
        self._grants[agent_name] = grant
        return grant
    
    async def request_elevation(
        self,
        agent_name: str,
        tools: set[str],
        task: str,
        approver: Optional[callable] = None,
    ) -> set[str]:
        """Request elevation for additional tools."""
        if not approver:
            return set()
        
        # Get current grant
        current = self._grants.get(agent_name)
        
        # Request approval
        approved = await approver(
            agent_name=agent_name,
            tools=tools,
            task=task,
        )
        
        if approved and current:
            current.tools.update(approved)
            current.elevated_tools.update(approved)
            return approved
        
        return set()
    
    def get_grant(self, agent_name: str) -> Optional[ToolGrant]:
        """Get current tool grant for an agent."""
        return self._grants.get(agent_name)
    
    def revoke_grant(self, agent_name: str) -> bool:
        """Revoke tool grant for an agent."""
        if agent_name in self._grants:
            del self._grants[agent_name]
            return True
        return False
    
    def create_tool_request(
        self,
        agent_name: str,
        role: str,
        task: str,
    ) -> ToolRequest:
        """Create a tool request for analysis."""
        allowed = self._get_allowed_tools(role)
        required = self._analyze_requirements(task)
        needs_elevation = required - allowed
        
        return ToolRequest(
            agent_name=agent_name,
            role=role,
            task=task,
            requested_tools=required,
            required_tools=required & allowed,
            optional_tools=needs_elevation,
            needs_elevation=bool(needs_elevation),
            reason=f"Task requires: {', '.join(sorted(required))}",
        )
    
    def validate_tool_use(self, agent_name: str, tool_name: str) -> bool:
        """Validate that an agent can use a tool."""
        grant = self._grants.get(agent_name)
        if not grant:
            return False
        
        return tool_name in grant.tools
    
    def get_available_tools(self, role: str) -> set[str]:
        """Get all available tools for a role."""
        return self._get_allowed_tools(role)
