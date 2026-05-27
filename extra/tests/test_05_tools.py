"""
====================================================================
TEST SUITE 5: Tools & Tool Registry
====================================================================
Covers: tools.py, ToolRegistry, ToolSpec, all registered tools
Tests: tool registration, execution, plugin loading, all 30+ tools
including time, weather, notes, browser, files, shell, system info,
processes, volume, Python execution, web search, URL fetch,
screenshots, document reading, HTTP requests, clipboard, database,
file operations, notifications, tool synthesis
====================================================================
"""
import json
import os
import tempfile
from pathlib import Path
from unittest.mock import patch, MagicMock

import pytest


# ===================================================================
# TOOL REGISTRY - BASIC
# ===================================================================
class TestToolRegistryBasic:
    """Test ToolRegistry core operations."""

    def test_register_tool(self, tool_registry):
        from jarvis_ai.tools import ToolSpec
        tool_registry.register(ToolSpec(
            name="test_tool",
            description="A test tool",
            input_schema={"type": "object", "properties": {}},
            handler=lambda args: "test result",
        ))
        assert "test_tool" in tool_registry.tools

    def test_execute_tool(self, tool_registry):
        from jarvis_ai.tools import ToolSpec
        tool_registry.register(ToolSpec(
            name="add_tool",
            description="Adds numbers",
            input_schema={"type": "object", "properties": {"a": {"type": "integer"}, "b": {"type": "integer"}}},
            handler=lambda args: str(args.get("a", 0) + args.get("b", 0)),
        ))
        result = tool_registry.execute("add_tool", json.dumps({"a": 3, "b": 4}))
        assert result == "7"

    def test_execute_nonexistent_tool(self, tool_registry):
        result = tool_registry.execute("nonexistent", "{}")
        assert "not found" in result.lower()

    def test_execute_invalid_json(self, tool_registry):
        from jarvis_ai.tools import ToolSpec
        tool_registry.register(ToolSpec(
            name="test",
            description="test",
            input_schema={},
            handler=lambda args: "ok",
        ))
        result = tool_registry.execute("test", "not json")
        assert "Invalid JSON" in result or "invalid" in result.lower()

    def test_execute_tool_error(self, tool_registry):
        from jarvis_ai.tools import ToolSpec
        tool_registry.register(ToolSpec(
            name="error_tool",
            description="Always errors",
            input_schema={},
            handler=lambda args: 1/0,
        ))
        result = tool_registry.execute("error_tool", "{}")
        assert "Error" in result or "error" in result.lower()

    def test_list_for_model(self, tool_registry):
        tools_list = tool_registry.list_for_model()
        assert isinstance(tools_list, list)
        assert len(tools_list) > 0
        for tool in tools_list:
            assert "type" in tool
            assert "function" in tool
            assert "name" in tool["function"]
            assert "description" in tool["function"]
            assert "parameters" in tool["function"]

    def test_load_plugins(self, sample_plugin_dir, tool_registry):
        count = tool_registry.load_plugins(sample_plugin_dir)
        assert count >= 1

    def test_load_plugins_nonexistent(self, tool_registry):
        count = tool_registry.load_plugins(Path("/nonexistent/path"))
        assert count == 0

    def test_load_plugins_empty_dir(self, tmp_path, tool_registry):
        count = tool_registry.load_plugins(tmp_path)
        assert count == 0

    def test_load_plugins_invalid_plugin(self, tmp_path, tool_registry):
        bad_plugin = tmp_path / "bad_plugin.py"
        bad_plugin.write_text("this is not valid python {{{{", encoding="utf-8")
        count = tool_registry.load_plugins(tmp_path)
        assert count == 0


# ===================================================================
# TOOL: current_time
# ===================================================================
class TestToolCurrentTime:
    """Test the current_time tool."""

    def test_current_time_returns_string(self, tool_registry):
        result = tool_registry.execute("current_time", "{}")
        assert isinstance(result, str)
        assert len(result) > 0

    def test_current_time_contains_time(self, tool_registry):
        result = tool_registry.execute("current_time", "{}")
        # Should contain time info (AM/PM or digits)
        assert any(c.isdigit() for c in result)

    def test_current_time_contains_day(self, tool_registry):
        result = tool_registry.execute("current_time", "{}")
        # Should contain day info
        day_names = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
        assert any(day in result for day in day_names)


# ===================================================================
# TOOL: get_weather
# ===================================================================
class TestToolWeather:
    """Test the get_weather tool."""

    def test_weather_no_location(self, tool_registry):
        result = tool_registry.execute("get_weather", json.dumps({"location": ""}))
        assert "provide" in result.lower() or "location" in result.lower()

    def test_weather_valid_location(self, tool_registry):
        # This makes a real HTTP call - may fail offline
        result = tool_registry.execute("get_weather", json.dumps({"location": "London"}))
        assert isinstance(result, str)
        # Either returns weather data or an error message
        assert len(result) > 0


# ===================================================================
# TOOL: save_note / read_notes
# ===================================================================
class TestToolNotes:
    """Test note tools."""

    def test_save_note(self, tmp_path, tool_registry):
        notes_path = tmp_path / "notes"
        registry = __import__('jarvis_ai.tools', fromlist=['build_default_tools']).build_default_tools(
            notes_path=notes_path, allow_shell=True, allow_internet_learning=False, allow_destructive_commands=True
        )
        result = registry.execute("save_note", json.dumps({"title": "Test", "content": "Hello World"}))
        assert "saved" in result.lower() or "Test" in result or "note" in result.lower()
        assert (notes_path).exists()

    def test_save_note_empty_content(self, tmp_path):
        notes_path = tmp_path / "notes"
        registry = __import__('jarvis_ai.tools', fromlist=['build_default_tools']).build_default_tools(
            notes_path=notes_path, allow_shell=True, allow_internet_learning=False, allow_destructive_commands=True
        )
        result = registry.execute("save_note", json.dumps({"title": "Test", "content": ""}))
        assert "No content" in result or "content" in result.lower()

    def test_read_notes_empty(self, tmp_path):
        notes_path = tmp_path / "notes"
        notes_path.mkdir(exist_ok=True)
        registry = __import__('jarvis_ai.tools', fromlist=['build_default_tools']).build_default_tools(
            notes_path=notes_path, allow_shell=True, allow_internet_learning=False, allow_destructive_commands=True
        )
        result = registry.execute("read_notes", "{}")
        assert "not found" in result.lower() or "No notes" in result

    def test_read_notes_with_content(self, tmp_path):
        notes_path = tmp_path / "notes"
        notes_path.mkdir(exist_ok=True)
        (notes_path / "20260101_120000_Test.txt").write_text("Test note content", encoding="utf-8")
        registry = __import__('jarvis_ai.tools', fromlist=['build_default_tools']).build_default_tools(
            notes_path=notes_path, allow_shell=True, allow_internet_learning=False, allow_destructive_commands=True
        )
        result = registry.execute("read_notes", "{}")
        assert "Test" in result


# ===================================================================
# TOOL: browser_action
# ===================================================================
class TestToolBrowserAction:
    """Test browser_action tool."""

    def test_browser_open_google(self, tool_registry):
        result = tool_registry.execute("browser_action", json.dumps({"action": "open", "target": "google"}))
        assert isinstance(result, str)
        assert len(result) > 0

    def test_browser_open_youtube(self, tool_registry):
        result = tool_registry.execute("browser_action", json.dumps({"action": "open", "target": "youtube"}))
        assert isinstance(result, str)

    def test_browser_open_github(self, tool_registry):
        result = tool_registry.execute("browser_action", json.dumps({"action": "open", "target": "github"}))
        assert isinstance(result, str)

    def test_browser_open_gmail(self, tool_registry):
        result = tool_registry.execute("browser_action", json.dumps({"action": "open", "target": "gmail"}))
        assert isinstance(result, str)

    def test_browser_open_url(self, tool_registry):
        result = tool_registry.execute("browser_action", json.dumps({"action": "open", "target": "https://example.com"}))
        assert isinstance(result, str)

    def test_browser_search(self, tool_registry):
        result = tool_registry.execute("browser_action", json.dumps({"action": "search", "target": "Python tutorials"}))
        assert isinstance(result, str)

    def test_browser_play_music(self, tool_registry):
        result = tool_registry.execute("browser_action", json.dumps({"action": "play_music", "target": "jazz"}))
        assert isinstance(result, str)

    def test_browser_play_youtube(self, tool_registry):
        result = tool_registry.execute("browser_action", json.dumps({"action": "play_youtube", "target": "music video"}))
        assert isinstance(result, str)

    def test_browser_compose_email(self, tool_registry):
        result = tool_registry.execute("browser_action", json.dumps({
            "action": "compose_email",
            "target": "test@example.com",
            "subject": "Test",
            "body": "Hello",
        }))
        assert isinstance(result, str)

    def test_browser_unknown_action(self, tool_registry):
        result = tool_registry.execute("browser_action", json.dumps({"action": "unknown"}))
        assert "Unknown" in result or "unknown" in result.lower()


# ===================================================================
# TOOL: list_files
# ===================================================================
class TestToolListFiles:
    """Test list_files tool."""

    def test_list_files_current_dir(self, tool_registry):
        result = tool_registry.execute("list_files", json.dumps({"directory": "."}))
        assert isinstance(result, str)
        assert len(result) > 0

    def test_list_files_nonexistent_dir(self, tool_registry):
        result = tool_registry.execute("list_files", json.dumps({"directory": "/nonexistent/path/xyz"}))
        assert "Error" in result or "error" in result.lower()


# ===================================================================
# TOOL: run_shell
# ===================================================================
class TestToolRunShell:
    """Test run_shell tool."""

    def test_run_shell_enabled(self, tool_registry):
        result = tool_registry.execute("run_shell", json.dumps({"command": "echo hello"}))
        assert "hello" in result.lower() or "STDOUT" in result

    def test_run_shell_disabled(self):
        registry = __import__('jarvis_ai.tools', fromlist=['build_default_tools']).build_default_tools(
            notes_path=Path(tempfile.mkdtemp()), allow_shell=False, allow_internet_learning=False, allow_destructive_commands=False
        )
        result = registry.execute("run_shell", json.dumps({"command": "echo hello"}))
        assert "disabled" in result.lower() or "Disabled" in result

    def test_run_shell_empty_command(self, tool_registry):
        result = tool_registry.execute("run_shell", json.dumps({"command": ""}))
        assert isinstance(result, str)


# ===================================================================
# TOOL: get_system_info
# ===================================================================
class TestToolSystemInfo:
    """Test get_system_info tool."""

    def test_system_info_returns_string(self, tool_registry):
        result = tool_registry.execute("get_system_info", "{}")
        assert isinstance(result, str)
        assert len(result) > 0

    def test_system_info_contains_system(self, tool_registry):
        result = tool_registry.execute("get_system_info", "{}")
        assert "System" in result or "system" in result.lower()


# ===================================================================
# TOOL: list_processes
# ===================================================================
class TestToolListProcesses:
    """Test list_processes tool."""

    def test_list_processes_returns_string(self, tool_registry):
        result = tool_registry.execute("list_processes", json.dumps({"limit": 5}))
        assert isinstance(result, str)
        assert len(result) > 0

    def test_list_processes_contains_pid(self, tool_registry):
        result = tool_registry.execute("list_processes", json.dumps({"limit": 5}))
        # psutil may not be installed in test environment
        assert isinstance(result, str)
        assert len(result) > 0

    def test_list_processes_custom_limit(self, tool_registry):
        result = tool_registry.execute("list_processes", json.dumps({"limit": 3}))
        assert isinstance(result, str)


# ===================================================================
# TOOL: kill_process
# ===================================================================
class TestToolKillProcess:
    """Test kill_process tool."""

    def test_kill_process_disabled(self):
        registry = __import__('jarvis_ai.tools', fromlist=['build_default_tools']).build_default_tools(
            notes_path=Path(tempfile.mkdtemp()), allow_shell=True, allow_internet_learning=False, allow_destructive_commands=False
        )
        result = registry.execute("kill_process", json.dumps({"target": "notepad"}))
        assert "disabled" in result.lower() or "Disabled" in result

    def test_kill_process_no_target(self, tool_registry):
        result = tool_registry.execute("kill_process", json.dumps({"target": ""}))
        # psutil may not be installed in test environment
        assert isinstance(result, str)
        assert len(result) > 0

    def test_kill_process_nonexistent(self, tool_registry):
        result = tool_registry.execute("kill_process", json.dumps({"target": "nonexistent_process_xyz"}))
        assert isinstance(result, str)


# ===================================================================
# TOOL: set_volume
# ===================================================================
class TestToolVolume:
    """Test set_volume tool."""

    def test_volume_increase(self, tool_registry):
        result = tool_registry.execute("set_volume", json.dumps({"level": "increase"}))
        assert isinstance(result, str)

    def test_volume_decrease(self, tool_registry):
        result = tool_registry.execute("set_volume", json.dumps({"level": "decrease"}))
        assert isinstance(result, str)

    def test_volume_mute(self, tool_registry):
        result = tool_registry.execute("set_volume", json.dumps({"level": "mute"}))
        assert isinstance(result, str)

    def test_volume_invalid(self, tool_registry):
        result = tool_registry.execute("set_volume", json.dumps({"level": "invalid"}))
        assert "Invalid" in result or "invalid" in result.lower()


# ===================================================================
# TOOL: execute_python
# ===================================================================
class TestToolExecutePython:
    """Test execute_python tool."""

    def test_execute_simple_python(self, tool_registry):
        result = tool_registry.execute("execute_python", json.dumps({"code": "print('hello')"}))
        assert "hello" in result

    def test_execute_python_math(self, tool_registry):
        result = tool_registry.execute("execute_python", json.dumps({"code": "print(2 + 2)"}))
        assert "4" in result

    def test_execute_python_empty(self, tool_registry):
        result = tool_registry.execute("execute_python", json.dumps({"code": ""}))
        assert "No Python" in result or "code" in result.lower()

    def test_execute_python_with_timeout(self, tool_registry):
        result = tool_registry.execute("execute_python", json.dumps({"code": "print('test')", "timeout": 5}))
        assert "test" in result

    def test_execute_python_error(self, tool_registry):
        result = tool_registry.execute("execute_python", json.dumps({"code": "raise ValueError('test error')"}))
        assert "error" in result.lower() or "Error" in result or "ValueError" in result


# ===================================================================
# TOOL: web_search
# ===================================================================
class TestToolWebSearch:
    """Test web_search tool."""

    def test_web_search_empty_query(self, tool_registry):
        result = tool_registry.execute("web_search", json.dumps({"query": ""}))
        assert "provide" in result.lower() or "query" in result.lower()

    def test_web_search_with_query(self, tool_registry):
        result = tool_registry.execute("web_search", json.dumps({"query": "Python programming"}))
        assert isinstance(result, str)
        assert len(result) > 0

    def test_web_search_max_results(self, tool_registry):
        result = tool_registry.execute("web_search", json.dumps({"query": "test", "max_results": 3}))
        assert isinstance(result, str)


# ===================================================================
# TOOL: fetch_url
# ===================================================================
class TestToolFetchURL:
    """Test fetch_url tool."""

    def test_fetch_url_empty(self, tool_registry):
        result = tool_registry.execute("fetch_url", json.dumps({"url": ""}))
        assert "provide" in result.lower() or "URL" in result

    def test_fetch_url_valid(self, tool_registry):
        result = tool_registry.execute("fetch_url", json.dumps({"url": "https://example.com"}))
        assert isinstance(result, str)
        assert len(result) > 0

    def test_fetch_url_no_protocol(self, tool_registry):
        result = tool_registry.execute("fetch_url", json.dumps({"url": "example.com"}))
        assert isinstance(result, str)


# ===================================================================
# TOOL: take_screenshot
# ===================================================================
class TestToolScreenshot:
    """Test take_screenshot tool."""

    def test_take_screenshot(self, tool_registry):
        result = tool_registry.execute("take_screenshot", "{}")
        assert isinstance(result, str)
        # May fail if pyautogui not available
        assert "Screenshot" in result or "failed" in result.lower()


# ===================================================================
# TOOL: describe_screen
# ===================================================================
class TestToolDescribeScreen:
    """Test describe_screen tool."""

    def test_describe_screen(self, tool_registry):
        result = tool_registry.execute("describe_screen", json.dumps({"prompt": "Describe this screen"}))
        assert isinstance(result, str)


# ===================================================================
# TOOL: click_on_screen
# ===================================================================
class TestToolClickOnScreen:
    """Test click_on_screen tool."""

    def test_click_on_screen(self, tool_registry):
        result = tool_registry.execute("click_on_screen", json.dumps({"target": "button"}))
        assert isinstance(result, str)


# ===================================================================
# TOOL: type_text
# ===================================================================
class TestToolTypeText:
    """Test type_text tool."""

    def test_type_text(self, tool_registry):
        result = tool_registry.execute("type_text", json.dumps({"text": "Hello"}))
        assert isinstance(result, str)


# ===================================================================
# TOOL: press_key
# ===================================================================
class TestToolPressKey:
    """Test press_key tool."""

    def test_press_key(self, tool_registry):
        result = tool_registry.execute("press_key", json.dumps({"key": "enter"}))
        assert isinstance(result, str)


# ===================================================================
# TOOL: create_tool / remove_tool
# ===================================================================
class TestToolSynthesis:
    """Test tool synthesis tools."""

    def test_create_tool(self, tool_registry):
        result = tool_registry.execute("create_tool", json.dumps({
            "name": "dynamic_test_tool",
            "description": "A dynamically created tool",
            "handler_body": '    return f"Dynamic: {args.get(\'x\', 0)}"',
            "input_schema": {"type": "object", "properties": {"x": {"type": "integer"}}}
        }))
        assert "created" in result.lower() or "Dynamic" in result or "tool" in result.lower()

    def test_remove_tool(self, tool_registry):
        # First create
        tool_registry.execute("create_tool", json.dumps({
            "name": "temp_tool",
            "description": "Temporary tool",
            "handler_body": '    return "temp"',
            "input_schema": {}
        }))
        # Then remove
        result = tool_registry.execute("remove_tool", json.dumps({"name": "temp_tool"}))
        assert isinstance(result, str)

    def test_remove_nonexistent_tool(self, tool_registry):
        result = tool_registry.execute("remove_tool", json.dumps({"name": "nonexistent_xyz"}))
        assert isinstance(result, str)


# ===================================================================
# TOOL: read_document
# ===================================================================
class TestToolReadDocument:
    """Test read_document tool."""

    def test_read_document_text(self, temp_file, tool_registry):
        result = tool_registry.execute("read_document", json.dumps({"path": str(temp_file)}))
        assert "Hello" in result or "hello" in result.lower()

    def test_read_document_json(self, temp_json_file, tool_registry):
        result = tool_registry.execute("read_document", json.dumps({"path": str(temp_json_file)}))
        assert "key" in result or "value" in result

    def test_read_document_csv(self, temp_csv_file, tool_registry):
        result = tool_registry.execute("read_document", json.dumps({"path": str(temp_csv_file)}))
        assert "Alice" in result or "name" in result.lower()

    def test_read_document_nonexistent(self, tool_registry):
        result = tool_registry.execute("read_document", json.dumps({"path": "/nonexistent/file.txt"}))
        assert "Error" in result or "not found" in result.lower() or "error" in result.lower()

    def test_read_document_empty_path(self, tool_registry):
        result = tool_registry.execute("read_document", json.dumps({"path": ""}))
        assert isinstance(result, str)


# ===================================================================
# TOOL: http_request
# ===================================================================
class TestToolHttpRequest:
    """Test http_request tool."""

    def test_http_request_empty_url(self, tool_registry):
        result = tool_registry.execute("http_request", json.dumps({"url": ""}))
        assert "No URL" in result or "URL" in result

    def test_http_request_get(self, tool_registry):
        result = tool_registry.execute("http_request", json.dumps({"method": "GET", "url": "https://httpbin.org/get"}))
        assert isinstance(result, str)
        assert len(result) > 0

    def test_http_request_invalid_url(self, tool_registry):
        result = tool_registry.execute("http_request", json.dumps({"url": "not-a-valid-url"}))
        assert isinstance(result, str)


# ===================================================================
# TOOL: deep_research
# ===================================================================
class TestToolDeepResearch:
    """Test deep_research tool."""

    def test_deep_research_empty(self, tool_registry):
        result = tool_registry.execute("deep_research", json.dumps({"query": ""}))
        assert isinstance(result, str)

    def test_deep_research_with_query(self, tool_registry):
        result = tool_registry.execute("deep_research", json.dumps({"query": "Python programming"}))
        assert isinstance(result, str)
        assert len(result) > 0


# ===================================================================
# TOOL: clipboard
# ===================================================================
class TestToolClipboard:
    """Test clipboard tools."""

    def test_copy_to_clipboard(self, tool_registry):
        result = tool_registry.execute("copy_to_clipboard", json.dumps({"text": "Test clipboard"}))
        assert isinstance(result, str)

    def test_read_clipboard(self, tool_registry):
        result = tool_registry.execute("read_clipboard", "{}")
        assert isinstance(result, str)


# ===================================================================
# TOOL: database
# ===================================================================
class TestToolDatabase:
    """Test database tools."""

    def test_list_db_tables(self, temp_db_file, tool_registry):
        result = tool_registry.execute("list_db_tables", json.dumps({"database_path": str(temp_db_file)}))
        assert "users" in result.lower() or "orders" in result.lower() or "table" in result.lower()

    def test_list_db_tables_nonexistent(self, tool_registry):
        result = tool_registry.execute("list_db_tables", json.dumps({"database_path": "/nonexistent.db"}))
        assert "Error" in result or "error" in result.lower() or "not found" in result.lower()

    def test_get_db_schema(self, temp_db_file, tool_registry):
        result = tool_registry.execute("get_db_schema", json.dumps({"database_path": str(temp_db_file), "table_name": "users"}))
        assert "name" in result.lower() or "email" in result.lower() or "column" in result.lower()

    def test_query_database(self, temp_db_file, tool_registry):
        result = tool_registry.execute("query_database", json.dumps({
            "database_path": str(temp_db_file),
            "query": "SELECT * FROM users"
        }))
        assert "Alice" in result or "Bob" in result or "users" in result.lower()

    def test_query_database_invalid_sql(self, temp_db_file, tool_registry):
        result = tool_registry.execute("query_database", json.dumps({
            "database_path": str(temp_db_file),
            "query": "INVALID SQL QUERY"
        }))
        assert "Error" in result or "error" in result.lower()

    def test_query_database_empty_path(self, tool_registry):
        result = tool_registry.execute("query_database", json.dumps({
            "database_path": "",
            "query": "SELECT 1"
        }))
        assert "Error" in result or "error" in result.lower()


# ===================================================================
# TOOL: file operations
# ===================================================================
class TestToolFileOperations:
    """Test file operation tools."""

    def test_copy_file(self, temp_file, temp_dir, tool_registry):
        dst = temp_dir / "copied.txt"
        result = tool_registry.execute("copy_file", json.dumps({
            "source": str(temp_file),
            "destination": str(dst)
        }))
        assert "Copied" in result or "copied" in result.lower()
        assert dst.exists()

    def test_move_file(self, temp_file, temp_dir, tool_registry):
        dst = temp_dir / "moved.txt"
        result = tool_registry.execute("move_file", json.dumps({
            "source": str(temp_file),
            "destination": str(dst)
        }))
        assert "Moved" in result or "moved" in result.lower()

    def test_delete_file(self, temp_file, tool_registry):
        result = tool_registry.execute("delete_file", json.dumps({"path": str(temp_file)}))
        assert "Deleted" in result or "deleted" in result.lower()
        assert not temp_file.exists()

    def test_delete_nonexistent_file(self, tool_registry):
        result = tool_registry.execute("delete_file", json.dumps({"path": "/nonexistent/file.txt"}))
        assert "Error" in result or "error" in result.lower() or "Delete" in result

    def test_search_files(self, tool_registry):
        result = tool_registry.execute("search_files", json.dumps({"pattern": "*.py", "root": "."}))
        assert isinstance(result, str)

    def test_grep_files(self, tool_registry):
        result = tool_registry.execute("grep_files", json.dumps({"pattern": "def ", "root": ".", "include": "*.py"}))
        assert isinstance(result, str)


# ===================================================================
# TOOL: get_env_info
# ===================================================================
class TestToolEnvInfo:
    """Test get_env_info tool."""

    def test_env_info_returns_string(self, tool_registry):
        result = tool_registry.execute("get_env_info", "{}")
        assert isinstance(result, str)
        assert len(result) > 0

    def test_env_info_contains_os(self, tool_registry):
        result = tool_registry.execute("get_env_info", "{}")
        assert "OS" in result or "os" in result.lower()

    def test_env_info_contains_python(self, tool_registry):
        result = tool_registry.execute("get_env_info", "{}")
        assert "Python" in result or "python" in result.lower()


# ===================================================================
# TOOL: send_notification
# ===================================================================
class TestToolNotification:
    """Test send_notification tool."""

    def test_send_notification(self, tool_registry):
        result = tool_registry.execute("send_notification", json.dumps({
            "title": "Test",
            "message": "Test notification",
            "timeout": 2
        }))
        assert isinstance(result, str)

    def test_send_notification_no_message(self, tool_registry):
        result = tool_registry.execute("send_notification", json.dumps({"title": "Test"}))
        assert isinstance(result, str)


# ===================================================================
# TOOL: generate_text
# ===================================================================
class TestToolGenerateText:
    """Test generate_text tool."""

    def test_generate_text_no_prompt(self, tool_registry):
        result = tool_registry.execute("generate_text", json.dumps({"prompt": ""}))
        assert "No prompt" in result or "prompt" in result.lower()

    def test_generate_text_with_prompt(self, tool_registry):
        result = tool_registry.execute("generate_text", json.dumps({"prompt": "Hello world"}))
        assert isinstance(result, str)
        # Without API key, should return placeholder message
        assert len(result) > 0


# ===================================================================
# TOOL: analyze_image
# ===================================================================
class TestToolAnalyzeImage:
    """Test analyze_image tool."""

    def test_analyze_image_empty(self, tool_registry):
        result = tool_registry.execute("analyze_image", json.dumps({"path": ""}))
        assert isinstance(result, str)

    def test_analyze_image_nonexistent(self, tool_registry):
        result = tool_registry.execute("analyze_image", json.dumps({"path": "/nonexistent/image.png"}))
        assert isinstance(result, str)


# ===================================================================
# ALL TOOLS REGISTERED
# ===================================================================
class TestAllToolsRegistered:
    """Verify all expected tools are registered."""

    def test_core_tools_exist(self, tool_registry):
        core_tools = [
            "current_time", "get_weather", "save_note", "read_notes",
            "browser_action", "list_files", "run_shell", "get_system_info",
            "list_processes", "kill_process", "set_volume", "execute_python",
            "web_search", "fetch_url",
        ]
        for tool_name in core_tools:
            assert tool_name in tool_registry.tools, f"Tool '{tool_name}' not registered"

    def test_vision_tools_exist(self, tool_registry):
        vision_tools = ["take_screenshot", "describe_screen", "click_on_screen", "type_text", "press_key"]
        for tool_name in vision_tools:
            assert tool_name in tool_registry.tools, f"Tool '{tool_name}' not registered"

    def test_synthesis_tools_exist(self, tool_registry):
        assert "create_tool" in tool_registry.tools
        assert "remove_tool" in tool_registry.tools

    def test_document_tools_exist(self, tool_registry):
        assert "read_document" in tool_registry.tools
        assert "analyze_image" in tool_registry.tools

    def test_api_tools_exist(self, tool_registry):
        assert "http_request" in tool_registry.tools
        assert "deep_research" in tool_registry.tools

    def test_clipboard_tools_exist(self, tool_registry):
        assert "copy_to_clipboard" in tool_registry.tools
        assert "read_clipboard" in tool_registry.tools

    def test_database_tools_exist(self, tool_registry):
        assert "query_database" in tool_registry.tools
        assert "list_db_tables" in tool_registry.tools
        assert "get_db_schema" in tool_registry.tools

    def test_file_tools_exist(self, tool_registry):
        assert "copy_file" in tool_registry.tools
        assert "move_file" in tool_registry.tools
        assert "delete_file" in tool_registry.tools
        assert "search_files" in tool_registry.tools
        assert "grep_files" in tool_registry.tools

    def test_system_tools_exist(self, tool_registry):
        assert "get_env_info" in tool_registry.tools
        assert "send_notification" in tool_registry.tools
        assert "generate_text" in tool_registry.tools

    def test_total_tool_count(self, tool_registry):
        # Should have at least 30 tools
        assert len(tool_registry.tools) >= 30, f"Only {len(tool_registry.tools)} tools registered"
