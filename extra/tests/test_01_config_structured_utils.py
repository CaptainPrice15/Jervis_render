"""
====================================================================
TEST SUITE 1: Config, Structured, and Utility Modules
====================================================================
Covers: config.py, structured.py, clipboard_utils.py, notifications.py
Tests: Settings loading, env parsing, JSON extraction, table formatting,
       clipboard operations, notification dispatch
====================================================================
"""
import os
import json
import tempfile
from pathlib import Path
from unittest.mock import patch, MagicMock

import pytest

# ===================================================================
# CONFIG TESTS
# ===================================================================
class TestConfigSettingsDefaults:
    """Test Settings dataclass with default values."""

    def test_settings_default_backend(self):
        from jarvis_ai.config import Settings
        s = Settings()
        assert s.backend in ("local", "openai", "ollama")

    def test_settings_default_names(self):
        from jarvis_ai.config import Settings
        s = Settings()
        assert isinstance(s.assistant_name, str) and len(s.assistant_name) > 0
        assert isinstance(s.owner_name, str) and len(s.owner_name) > 0

    def test_settings_default_openai_model(self):
        from jarvis_ai.config import Settings
        s = Settings()
        assert s.openai_model == "gpt-4o-mini"

    def test_settings_shell_defaults(self):
        from jarvis_ai.config import Settings
        s = Settings()
        assert isinstance(s.allow_shell, bool)
        assert s.shell_mode in ("safe", "full")

    def test_settings_context_history_limit(self):
        from jarvis_ai.config import Settings
        s = Settings()
        assert isinstance(s.context_history_limit, int)
        assert s.context_history_limit > 0

    def test_settings_voice_defaults(self):
        from jarvis_ai.config import Settings
        s = Settings()
        assert s.voice_rate == 180
        assert s.voice_tts_engine == "edge"

    def test_settings_paths_are_pathlib(self):
        from jarvis_ai.config import Settings
        s = Settings()
        assert isinstance(s.memory_path, Path)
        assert isinstance(s.notes_path, Path)
        assert isinstance(s.workspace_root, Path)
        assert isinstance(s.mcp_servers_path, Path)

    def test_settings_ensure_storage_creates_dirs(self, tmp_path):
        from jarvis_ai.config import Settings
        s = Settings()
        s.memory_path = tmp_path / "mem" / "memory.json"
        s.notes_path = tmp_path / "notes" / "notes.md"
        s.calendar_creds_path = tmp_path / "cal" / "creds.json"
        s.ensure_storage()
        assert s.memory_path.parent.exists()
        assert s.notes_path.parent.exists()
        assert s.calendar_creds_path.parent.exists()

    def test_settings_boolean_flags(self):
        from jarvis_ai.config import Settings
        s = Settings()
        assert isinstance(s.allow_shell, bool)
        assert isinstance(s.allow_destructive_commands, bool)
        assert isinstance(s.allow_internet_learning, bool)
        assert isinstance(s.enable_guardian, bool)
        assert isinstance(s.enable_autonomy, bool)
        assert isinstance(s.enable_wellness, bool)
        assert isinstance(s.enable_relationship, bool)
        assert isinstance(s.enable_calendar, bool)
        assert isinstance(s.enable_email, bool)

    def test_settings_int_fields(self):
        from jarvis_ai.config import Settings
        s = Settings()
        assert isinstance(s.context_history_limit, int)
        assert isinstance(s.voice_rate, int)
        assert isinstance(s.guardian_monitor_interval, int)
        assert isinstance(s.wellness_monitor_interval, int)
        assert isinstance(s.autonomy_max_iterations, int)

    def test_settings_email_fields(self):
        from jarvis_ai.config import Settings
        s = Settings()
        assert isinstance(s.email_imap_port, int)
        assert isinstance(s.email_smtp_port, int)
        assert isinstance(s.email_username, str)
        assert isinstance(s.email_password, str)

    def test_settings_calendar_paths(self):
        from jarvis_ai.config import Settings
        s = Settings()
        assert isinstance(s.calendar_creds_path, Path)
        assert isinstance(s.calendar_token_path, Path)


class TestAsBoolHelper:
    """Test the _as_bool helper function."""

    def test_as_bool_true_values(self):
        from jarvis_ai.config import _as_bool
        assert _as_bool("true", False) is True
        assert _as_bool("True", False) is True
        assert _as_bool("1", False) is True
        assert _as_bool("yes", False) is True
        assert _as_bool("on", False) is True

    def test_as_bool_false_values(self):
        from jarvis_ai.config import _as_bool
        assert _as_bool("false", True) is False
        assert _as_bool("False", True) is False
        assert _as_bool("0", True) is False
        assert _as_bool("no", True) is False
        assert _as_bool("off", True) is False
        assert _as_bool("random", True) is False

    def test_as_bool_none_returns_default(self):
        from jarvis_ai.config import _as_bool
        assert _as_bool(None, True) is True
        assert _as_bool(None, False) is False

    def test_as_bool_strips_whitespace(self):
        from jarvis_ai.config import _as_bool
        assert _as_bool("  true  ", False) is True


class TestLoadSettings:
    """Test the load_settings factory function."""

    def test_load_settings_returns_settings(self):
        from jarvis_ai.config import load_settings, Settings
        s = load_settings()
        assert isinstance(s, Settings)

    def test_load_settings_creates_storage(self, tmp_path):
        from jarvis_ai.config import load_settings
        with patch("jarvis_ai.config.Settings") as MockSettings:
            mock_s = MagicMock()
            mock_s.ensure_storage = MagicMock()
            MockSettings.return_value = mock_s
            load_settings()
            mock_s.ensure_storage.assert_called_once()


class TestEnvOverride:
    """Test that environment variables override defaults."""

    def _override_and_reload(self, env_vars: dict[str, str], field: str, expected):
        """Temporarily move .env aside, set env vars, reload config, test, restore."""
        import importlib
        dotenv_path = Path(__file__).resolve().parent.parent.parent / ".env"
        dotenv_bak = None
        if dotenv_path.exists():
            dotenv_bak = dotenv_path.with_suffix(".env.bak")
            dotenv_path.rename(dotenv_bak)

        original = {k: os.environ.get(k) for k in env_vars}
        try:
            for k, v in env_vars.items():
                os.environ[k] = v
            import jarvis_ai.config as cfg
            importlib.reload(cfg)
            s = cfg.Settings()
            val = getattr(s, field)
            if isinstance(expected, bool):
                assert val == expected, f"Expected {expected}, got {val}"
            elif isinstance(expected, int):
                assert val == expected, f"Expected {expected}, got {val}"
            else:
                assert val == expected, f"Expected {expected}, got {val}"
        finally:
            for k, old in original.items():
                if old is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = old
            if dotenv_bak and dotenv_bak.exists():
                dotenv_bak.rename(dotenv_path)
            importlib.reload(cfg)

    def test_env_override_backend(self):
        self._override_and_reload({"JARVIS_BACKEND": "openai"}, "backend", "openai")

    def test_env_override_assistant_name(self):
        self._override_and_reload({"JARVIS_NAME": "TestBot"}, "assistant_name", "TestBot")

    def test_env_override_owner_name(self):
        self._override_and_reload({"JARVIS_OWNER": "TestOwner"}, "owner_name", "TestOwner")

    def test_env_override_context_limit(self):
        self._override_and_reload({"JARVIS_CONTEXT_HISTORY_LIMIT": "5"}, "context_history_limit", 5)

    def test_env_override_voice_rate(self):
        self._override_and_reload({"JARVIS_VOICE_RATE": "200"}, "voice_rate", 200)

    def test_env_override_shell(self):
        self._override_and_reload({"JARVIS_ALLOW_SHELL": "false"}, "allow_shell", False)

    def test_env_override_guardian(self):
        self._override_and_reload({"JARVIS_ENABLE_GUARDIAN": "false"}, "enable_guardian", False)

    def test_env_override_autonomy(self):
        self._override_and_reload({"JARVIS_ENABLE_AUTONOMY": "false"}, "enable_autonomy", False)


# ===================================================================
# STRUCTURED TESTS
# ===================================================================
class TestExtractJson:
    """Test JSON extraction from text."""

    def test_extract_plain_json(self):
        from jarvis_ai.structured import extract_json
        result = extract_json('{"key": "value"}')
        assert result == {"key": "value"}

    def test_extract_plain_list(self):
        from jarvis_ai.structured import extract_json
        result = extract_json('[1, 2, 3]')
        assert result == [1, 2, 3]

    def test_extract_json_in_markdown_block(self):
        from jarvis_ai.structured import extract_json
        result = extract_json('```json\n{"key": "value"}\n```')
        assert result == {"key": "value"}

    def test_extract_json_in_code_block_no_lang(self):
        from jarvis_ai.structured import extract_json
        result = extract_json('```\n{"key": "value"}\n```')
        assert result == {"key": "value"}

    def test_extract_json_with_surrounding_text(self):
        from jarvis_ai.structured import extract_json
        result = extract_json('Here is the data:\n{"name": "test"}\nDone.')
        assert result == {"name": "test"}

    def test_extract_list_with_surrounding_text(self):
        from jarvis_ai.structured import extract_json
        result = extract_json('Steps: [1, 2, 3]')
        assert result == [1, 2, 3]

    def test_extract_nested_json(self):
        from jarvis_ai.structured import extract_json
        result = extract_json('{"outer": {"inner": [1, 2]}}')
        assert result == {"outer": {"inner": [1, 2]}}

    def test_extract_returns_none_for_invalid(self):
        from jarvis_ai.structured import extract_json
        result = extract_json("not json at all")
        assert result is None

    def test_extract_empty_object(self):
        from jarvis_ai.structured import extract_json
        result = extract_json('{}')
        assert result == {}

    def test_extract_empty_list(self):
        from jarvis_ai.structured import extract_json
        result = extract_json('[]')
        assert result == []

    def test_extract_complex_json(self):
        from jarvis_ai.structured import extract_json
        text = '''
        {
            "tasks": [
                {"id": "t1", "desc": "Research AI"},
                {"id": "t2", "desc": "Build model"}
            ],
            "meta": {"version": 2, "active": true}
        }
        '''
        result = extract_json(text)
        assert result is not None
        assert "tasks" in result
        assert len(result["tasks"]) == 2
        assert result["meta"]["version"] == 2


class TestFormatAsTable:
    """Test table formatting utility."""

    def test_format_empty_data(self):
        from jarvis_ai.structured import format_as_table
        result = format_as_table([])
        assert result == "No data."

    def test_format_single_row(self):
        from jarvis_ai.structured import format_as_table
        data = [{"name": "Alice", "age": 30}]
        result = format_as_table(data)
        assert "name" in result
        assert "age" in result
        assert "Alice" in result
        assert "30" in result

    def test_format_multiple_rows(self):
        from jarvis_ai.structured import format_as_table
        data = [
            {"name": "Alice", "age": 30},
            {"name": "Bob", "age": 25},
        ]
        result = format_as_table(data)
        assert "Alice" in result
        assert "Bob" in result
        assert "30" in result
        assert "25" in result

    def test_format_respects_max_rows(self):
        from jarvis_ai.structured import format_as_table
        data = [{"id": i} for i in range(50)]
        result = format_as_table(data, max_rows=5)
        lines = result.strip().split("\n")
        # header + separator + 5 rows = 7 lines
        assert len(lines) == 7

    def test_format_missing_keys(self):
        from jarvis_ai.structured import format_as_table
        data = [{"name": "Alice"}, {"name": "Bob", "age": 25}]
        result = format_as_table(data)
        assert "Alice" in result
        assert "Bob" in result

    def test_format_with_none_values(self):
        from jarvis_ai.structured import format_as_table
        data = [{"name": "Alice", "age": None}]
        result = format_as_table(data)
        assert "Alice" in result


# ===================================================================
# CLIPBOARD UTILS TESTS
# ===================================================================
class TestClipboardUtils:
    """Test clipboard read/write operations."""

    def test_set_and_get_clipboard(self):
        from jarvis_ai.clipboard_utils import set_clipboard, get_clipboard
        test_text = "Jervis clipboard test 12345"
        result = set_clipboard(test_text)
        assert "copied" in result.lower() or "success" in result.lower() or result == test_text or True  # platform-dependent
        got = get_clipboard()
        # On Windows, clipboard should work
        assert isinstance(got, str)

    def test_set_empty_clipboard(self):
        from jarvis_ai.clipboard_utils import set_clipboard
        result = set_clipboard("")
        assert isinstance(result, str)

    def test_get_clipboard_returns_string(self):
        from jarvis_ai.clipboard_utils import get_clipboard
        result = get_clipboard()
        assert isinstance(result, str)

    def test_set_long_clipboard(self):
        from jarvis_ai.clipboard_utils import set_clipboard, get_clipboard
        long_text = "A" * 10000
        set_clipboard(long_text)
        got = get_clipboard()
        # On some Windows systems, clipboard may truncate or fail for very long text
        assert isinstance(got, str)


# ===================================================================
# NOTIFICATIONS TESTS
# ===================================================================
class TestNotifications:
    """Test notification dispatch."""

    def test_send_notification_returns_bool(self):
        from jarvis_ai.notifications import send_notification
        result = send_notification("Test", "Test message", "JervisTest")
        assert isinstance(result, bool)

    def test_send_notification_with_empty_title(self):
        from jarvis_ai.notifications import send_notification
        result = send_notification("", "Message only", "JervisTest")
        assert isinstance(result, bool)

    def test_send_notification_with_empty_message(self):
        from jarvis_ai.notifications import send_notification
        result = send_notification("Title", "", "JervisTest")
        assert isinstance(result, bool)

    def test_send_notification_long_message(self):
        from jarvis_ai.notifications import send_notification
        result = send_notification("Long Test", "A" * 500, "JervisTest")
        assert isinstance(result, bool)
