import sys
sys.path.insert(0, '.')

from jarvis_ai.config import Settings, _as_bool
from jarvis_ai.memory import MemoryStore
from jarvis_ai.email_calendar_context import EmailCalendarContext, ContextUpdate
from datetime import datetime
from pathlib import Path
import tempfile
import os

def test_config_settings():
    print("Testing config settings...")
    settings = Settings()
    assert hasattr(settings, 'email_check_interval')
    assert hasattr(settings, 'calendar_check_interval')
    assert hasattr(settings, 'email_notify_unread')
    assert hasattr(settings, 'calendar_notify_events')
    assert settings.email_check_interval == 300
    assert settings.calendar_check_interval == 300
    print("  Config settings: PASS")

def test_memory_context_methods():
    print("Testing memory context methods...")
    with tempfile.TemporaryDirectory() as tmpdir:
        mem_path = Path(tmpdir) / 'memory.json'
        memory = MemoryStore(mem_path)
        memory.load()
        
        assert hasattr(memory, 'set_email_context')
        assert hasattr(memory, 'set_calendar_context')
        
        memory.set_email_context(5, "Test email", "test@example.com")
        assert memory.context.get('email_unread') == 5
        assert memory.context.get('email_summary') == "5 unread"
        
        memory.set_calendar_context(["Meeting at 2pm", "Call at 4pm"])
        assert "Meeting at 2pm" in memory.context.get('calendar_events', [])
        assert "calendar_summary" in memory.context
        
        snapshot = memory.context_snapshot(limit=20)
        assert any("emails:" in s for s in snapshot)
        print("  Memory context methods: PASS")

def test_email_calendar_context_init():
    print("Testing EmailCalendarContext initialization...")
    settings = Settings(enable_email=False, enable_calendar=False)
    
    ctx = EmailCalendarContext(settings)
    assert ctx._email_client is None
    assert ctx._calendar_client is None
    assert not ctx.available
    print("  EmailCalendarContext init (disabled): PASS")
    
    ctx2 = EmailCalendarContext(settings, on_update=lambda x: None)
    assert ctx2._on_update is not None
    print("  EmailCalendarContext with callback: PASS")

def test_context_update_dataclass():
    print("Testing ContextUpdate dataclass...")
    update = ContextUpdate(
        source="email",
        summary="3 new emails",
        details="Latest: from john@example.com",
        timestamp=datetime.now().isoformat()
    )
    assert update.source == "email"
    assert update.summary == "3 new emails"
    print("  ContextUpdate dataclass: PASS")

def test_get_current_context():
    print("Testing get_current_context...")
    settings = Settings(enable_email=False, enable_calendar=False)
    ctx = EmailCalendarContext(settings)
    
    result = ctx.get_current_context()
    assert result == {"email": {}, "calendar": {}}
    print("  get_current_context empty: PASS")

def test_format_context_summary():
    print("Testing format_context_summary...")
    settings = Settings(enable_email=False, enable_calendar=False)
    ctx = EmailCalendarContext(settings)
    
    summary = ctx.format_context_summary()
    assert "No email or calendar data" in summary
    print("  format_context_summary: PASS")

def main():
    print("=" * 50)
    print("Testing Email/Calendar Context Feature")
    print("=" * 50)
    
    test_config_settings()
    test_memory_context_methods()
    test_email_calendar_context_init()
    test_context_update_dataclass()
    test_get_current_context()
    test_format_context_summary()
    
    print("=" * 50)
    print("ALL TESTS PASSED!")
    print("=" * 50)

if __name__ == "__main__":
    main()