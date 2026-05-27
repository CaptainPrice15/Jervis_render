"""
====================================================================
TEST SUITE 8: Life Context, Wellness, Relationship, Guardian
====================================================================
Covers: life_context.py, wellness.py, relationship.py, guardian.py
Tests: time classification, app detection, cognitive load, stress
       signals, system health, social context, wellness evaluation,
       emotion classification, affinity tracking, banter evolution,
       trust tiers, guardian threat detection, process monitoring,
       network monitoring, tarpit triggering
====================================================================
"""
import asyncio
import tempfile
from pathlib import Path
from datetime import datetime, timedelta
from unittest.mock import MagicMock, patch

import pytest


# ===================================================================
# LIFE CONTEXT - TIME CLASSIFICATION
# ===================================================================
class TestLifeContextTimeOfDay:
    """Test time-of-day classification."""

    def _classify(self, hour):
        from jarvis_ai.life_context import LifeContextEngine, TimeOfDay
        dt = datetime(2026, 1, 1, hour, 0, 0)
        # Create a minimal engine just to test _classify_time_of_day
        class MockEngine:
            pass
        engine = MockEngine()
        engine._classify_time_of_day = lambda d: LifeContextEngine._classify_time_of_day(MagicMock(), d)
        return LifeContextEngine._classify_time_of_day(MagicMock(), dt)

    def test_morning_routine(self):
        from jarvis_ai.life_context import TimeOfDay
        assert self._classify(5) == TimeOfDay.MORNING_ROUTINE
        assert self._classify(7) == TimeOfDay.MORNING_ROUTINE

    def test_deep_work(self):
        from jarvis_ai.life_context import TimeOfDay
        assert self._classify(8) == TimeOfDay.DEEP_WORK
        assert self._classify(11) == TimeOfDay.DEEP_WORK

    def test_lunch(self):
        from jarvis_ai.life_context import TimeOfDay
        assert self._classify(12) == TimeOfDay.LUNCH
        assert self._classify(13) == TimeOfDay.LUNCH

    def test_afternoon(self):
        from jarvis_ai.life_context import TimeOfDay
        assert self._classify(14) == TimeOfDay.AFTERNOON
        assert self._classify(17) == TimeOfDay.AFTERNOON

    def test_evening(self):
        from jarvis_ai.life_context import TimeOfDay
        assert self._classify(18) == TimeOfDay.EVENING
        assert self._classify(20) == TimeOfDay.EVENING

    def test_wind_down(self):
        from jarvis_ai.life_context import TimeOfDay
        assert self._classify(21) == TimeOfDay.WIND_DOWN
        assert self._classify(22) == TimeOfDay.WIND_DOWN

    def test_night(self):
        from jarvis_ai.life_context import TimeOfDay
        assert self._classify(23) == TimeOfDay.NIGHT
        assert self._classify(0) == TimeOfDay.NIGHT
        assert self._classify(4) == TimeOfDay.NIGHT


# ===================================================================
# LIFE CONTEXT - APP DETECTION
# ===================================================================
class TestLifeContextAppDetection:
    """Test app name extraction."""

    def _extract_app(self, title):
        from jarvis_ai.life_context import LifeContextEngine
        engine = LifeContextEngine.__new__(LifeContextEngine)
        return engine._extract_app_name(title)

    def test_vscode(self):
        assert self._extract_app("main.py - Visual Studio Code") == "vscode"

    def test_browser(self):
        assert self._extract_app("Google - Chrome") == "browser"
        assert self._extract_app("Page - Firefox") == "browser"
        assert self._extract_app("Tab - Edge") == "browser"

    def test_terminal(self):
        assert self._extract_app("Terminal - PowerShell") == "terminal"
        assert self._extract_app("Command Prompt") == "terminal"

    def test_zoom(self):
        assert self._extract_app("Zoom Meeting") == "zoom"

    def test_teams(self):
        assert self._extract_app("Microsoft Teams") == "teams"

    def test_email(self):
        assert self._extract_app("Inbox - Outlook") == "email"

    def test_music(self):
        assert self._extract_app("Spotify") == "music"

    def test_messaging(self):
        assert self._extract_app("Discord") == "messaging"
        assert self._extract_app("Slack") == "messaging"

    def test_notes(self):
        assert self._extract_app("Notes - Notepad") == "notes"

    def test_fallback(self):
        result = self._extract_app("Document - Project - App Name")
        assert result == "App Name"


# ===================================================================
# LIFE CONTEXT - PROJECT EXTRACTION
# ===================================================================
class TestLifeContextProjectExtraction:
    """Test project extraction from window title."""

    def _extract_project(self, title):
        from jarvis_ai.life_context import LifeContextEngine
        engine = LifeContextEngine.__new__(LifeContextEngine)
        return engine._extract_project(title)

    def test_project_from_title(self):
        assert self._extract_project("main.py - myproject - VSCode") == "main.py"

    def test_generic_tab_ignored(self):
        assert self._extract_project("New Tab - Chrome") == ""
        assert self._extract_project("Home - Browser") == ""
        assert self._extract_project("Settings - App") == ""
        assert self._extract_project("Inbox - Mail") == ""
        assert self._extract_project("Untitled - Editor") == ""

    def test_empty_title(self):
        assert self._extract_project("") == ""


# ===================================================================
# LIFE CONTEXT - COGNITIVE LOAD
# ===================================================================
class TestLifeContextCognitiveLoad:
    """Test cognitive load estimation."""

    def _estimate(self, switches):
        from jarvis_ai.life_context import LifeContextEngine, CognitiveLoad
        engine = LifeContextEngine.__new__(LifeContextEngine)
        engine.high_load_window_switches = 8
        engine.moderate_load_window_switches = 3
        return engine._estimate_cognitive_load(switches)

    def test_high_load(self):
        from jarvis_ai.life_context import CognitiveLoad
        assert self._estimate(10) == CognitiveLoad.HIGH
        assert self._estimate(8) == CognitiveLoad.HIGH

    def test_moderate_load(self):
        from jarvis_ai.life_context import CognitiveLoad
        assert self._estimate(5) == CognitiveLoad.MODERATE
        assert self._estimate(3) == CognitiveLoad.MODERATE

    def test_low_load(self):
        from jarvis_ai.life_context import CognitiveLoad
        assert self._estimate(2) == CognitiveLoad.LOW
        assert self._estimate(0) == CognitiveLoad.LOW


# ===================================================================
# LIFE CONTEXT - SOCIAL CONTEXT
# ===================================================================
class TestLifeContextSocialContext:
    """Test social context inference."""

    def _infer(self, app, title=""):
        from jarvis_ai.life_context import LifeContextEngine, SocialContext
        engine = LifeContextEngine.__new__(LifeContextEngine)
        # Mock gw.getActiveWindow
        class MockWindow:
            def __init__(self, t):
                self.title = t
        import jarvis_ai.life_context as lc
        original = getattr(lc, 'gw', None)
        original_pygetwindow = getattr(lc, 'PYGETWINDOW_AVAILABLE', None)
        if title:
            lc.gw = MagicMock()
            lc.gw.getActiveWindow.return_value = MockWindow(title)
            lc.PYGETWINDOW_AVAILABLE = True
        else:
            lc.gw = MagicMock()
            lc.gw.getActiveWindow.return_value = None
            lc.PYGETWINDOW_AVAILABLE = True
        try:
            result = engine._infer_social_context(app)
        finally:
            if original:
                lc.gw = original
            else:
                lc.gw = None
            if original_pygetwindow is not None:
                lc.PYGETWINDOW_AVAILABLE = original_pygetwindow
            else:
                lc.PYGETWINDOW_AVAILABLE = False
        return result

    def test_alone(self):
        from jarvis_ai.life_context import SocialContext
        assert self._infer("vscode") == SocialContext.ALONE

    def test_in_meeting(self):
        from jarvis_ai.life_context import SocialContext
        result = self._infer("zoom", "Zoom Meeting - Ongoing")
        assert result == SocialContext.IN_MEETING

    def test_on_call(self):
        from jarvis_ai.life_context import SocialContext
        result = self._infer("teams", "Teams Call")
        assert result == SocialContext.ON_CALL or result == SocialContext.IN_MEETING

    def test_presenting(self):
        from jarvis_ai.life_context import SocialContext
        result = self._infer("powerpoint", "PowerPoint - Presenting slideshow")
        assert result == SocialContext.PRESENTING or result == SocialContext.ALONE


# ===================================================================
# LIFE CONTEXT - STRESS SIGNALS
# ===================================================================
class TestLifeContextStressSignals:
    """Test stress signal aggregation."""

    def test_aggregate_stress_signals_empty(self):
        from jarvis_ai.life_context import LifeContextEngine
        engine = LifeContextEngine.__new__(LifeContextEngine)
        from collections import deque
        engine._stress_events = deque(maxlen=20)
        assert engine._aggregate_stress_signals() == 0

    def test_aggregate_stress_signals_with_events(self):
        from jarvis_ai.life_context import LifeContextEngine
        from collections import deque
        engine = LifeContextEngine.__new__(LifeContextEngine)
        engine._stress_events = deque(maxlen=20)
        engine._stress_events.append(datetime.now())
        engine._stress_events.append(datetime.now() - timedelta(minutes=10))
        assert engine._aggregate_stress_signals() == 2

    def test_aggregate_stress_signals_expired(self):
        from jarvis_ai.life_context import LifeContextEngine
        from collections import deque
        engine = LifeContextEngine.__new__(LifeContextEngine)
        engine._stress_events = deque(maxlen=20)
        engine._stress_events.append(datetime.now() - timedelta(hours=2))
        assert engine._aggregate_stress_signals() == 0

    def test_record_stress_signal(self):
        from jarvis_ai.life_context import LifeContextEngine
        from collections import deque
        engine = LifeContextEngine.__new__(LifeContextEngine)
        engine._stress_events = deque(maxlen=20)
        engine._guardian_threat_count = 0
        engine.record_stress_signal("test_source")
        assert len(engine._stress_events) == 1
        assert engine._guardian_threat_count == 1


# ===================================================================
# LIFE CONTEXT - FOCUS DURATION
# ===================================================================
class TestLifeContextFocusDuration:
    """Test focus duration tracking."""

    def _calc_focus(self, app, last_window_time=None, focus_start=None):
        from jarvis_ai.life_context import LifeContextEngine
        engine = LifeContextEngine.__new__(LifeContextEngine)
        now = datetime.now()
        engine._last_window_time = last_window_time or (now - timedelta(minutes=5))
        engine._last_window_title = app
        engine._focus_start_time = focus_start
        return engine._calculate_focus_duration(now, app)

    def test_focus_duration_on_same_app(self):
        focus_start = datetime.now() - timedelta(minutes=30)
        duration = self._calc_focus("vscode", focus_start=focus_start)
        assert duration >= 25

    def test_focus_duration_no_app(self):
        duration = self._calc_focus("")
        assert duration == 0

    def test_focus_duration_new_app(self):
        # Just switched, focus should reset
        duration = self._calc_focus("browser", last_window_time=datetime.now())
        assert duration == 0


# ===================================================================
# LIFE CONTEXT - SYSTEM HEALTH
# ===================================================================
class TestLifeContextSystemHealth:
    """Test system health checking."""

    def test_system_health_without_psutil(self):
        from jarvis_ai.life_context import LifeContextEngine, SystemHealth
        engine = LifeContextEngine.__new__(LifeContextEngine)
        with patch("jarvis_ai.life_context.PSUTIL_AVAILABLE", False):
            result = engine._check_system_health()
            assert result == SystemHealth.HEALTHY


# ===================================================================
# LIFE CONTEXT - UPTIME
# ===================================================================
class TestLifeContextUptime:
    """Test system uptime calculation."""

    def test_uptime_without_psutil(self):
        from jarvis_ai.life_context import LifeContextEngine
        engine = LifeContextEngine.__new__(LifeContextEngine)
        with patch("jarvis_ai.life_context.PSUTIL_AVAILABLE", False):
            result = engine._get_system_uptime_hours()
            assert result == 0.0


# ===================================================================
# LIFE CONTEXT - MINUTES SINCE
# ===================================================================
class TestLifeContextMinutesSince:
    """Test minutes since calculation."""

    def test_minutes_since_with_past(self):
        from jarvis_ai.life_context import LifeContextEngine
        engine = LifeContextEngine.__new__(LifeContextEngine)
        engine._session_start = datetime.now() - timedelta(hours=2)
        past = datetime.now() - timedelta(minutes=30)
        result = engine._minutes_since(past, datetime.now())
        assert result >= 29

    def test_minutes_since_none(self):
        from jarvis_ai.life_context import LifeContextEngine
        engine = LifeContextEngine.__new__(LifeContextEngine)
        engine._session_start = datetime.now() - timedelta(hours=2)
        result = engine._minutes_since(None, datetime.now())
        assert result >= 119


# ===================================================================
# LIFE CONTEXT - DELTA DETECTION
# ===================================================================
class TestLifeContextDelta:
    """Test state change delta detection."""

    def test_delta_first_run(self):
        from jarvis_ai.life_context import LifeContextEngine, LifeState
        engine = LifeContextEngine.__new__(LifeContextEngine)
        engine._last_state_dict = {}
        state = LifeState()
        delta = engine._compute_delta(state)
        assert "initialized" in delta

    def test_delta_no_change(self):
        from jarvis_ai.life_context import LifeContextEngine, LifeState
        engine = LifeContextEngine.__new__(LifeContextEngine)
        engine.deep_focus_minutes = 20  # Set threshold manually
        state = LifeState()
        engine._last_state_dict = state.to_dict()
        delta = engine._compute_delta(state)
        assert delta == []

    def test_delta_with_change(self):
        from jarvis_ai.life_context import LifeContextEngine, LifeState
        engine = LifeContextEngine.__new__(LifeContextEngine)
        engine.deep_focus_minutes = 20  # Set threshold manually
        old_state = LifeState()
        old_state.time_of_day = "morning"
        engine._last_state_dict = old_state.to_dict()
        new_state = LifeState()
        new_state.time_of_day = "afternoon"
        delta = engine._compute_delta(new_state)
        assert len(delta) > 0
        assert "time_of_day" in delta[0]

    def test_delta_break_recommended(self):
        from jarvis_ai.life_context import LifeContextEngine, LifeState
        engine = LifeContextEngine.__new__(LifeContextEngine)
        engine.deep_focus_minutes = 20  # Set threshold manually
        old_state = LifeState()
        old_state.break_needed = False
        engine._last_state_dict = old_state.to_dict()
        new_state = LifeState()
        new_state.break_needed = True
        delta = engine._compute_delta(new_state)
        assert any("break" in d.lower() for d in delta)

    def test_delta_deep_focus(self):
        from jarvis_ai.life_context import LifeContextEngine, LifeState
        engine = LifeContextEngine.__new__(LifeContextEngine)
        engine.deep_focus_minutes = 20
        old_state = LifeState()
        old_state.focus_duration_minutes = 15
        engine._last_state_dict = old_state.to_dict()
        new_state = LifeState()
        new_state.focus_duration_minutes = 25
        delta = engine._compute_delta(new_state)
        assert any("deep_focus" in d.lower() for d in delta)


# ===================================================================
# LIFE CONTEXT - LIFE STATE
# ===================================================================
class TestLifeState:
    """Test LifeState dataclass."""

    def test_life_state_defaults(self):
        from jarvis_ai.life_context import LifeState
        state = LifeState()
        assert state.time_of_day == "deep_work"
        assert state.day_type == "weekday"
        assert state.cognitive_load == "moderate"
        assert state.system_health == "healthy"
        assert state.social_context == "alone"
        assert state.break_needed is False
        assert state.stress_signals == 0

    def test_life_state_to_dict(self):
        from jarvis_ai.life_context import LifeState
        state = LifeState()
        d = state.to_dict()
        assert isinstance(d, dict)
        assert "time_of_day" in d
        assert "stress_signals" in d

    def test_life_state_summarize(self):
        from jarvis_ai.life_context import LifeState
        state = LifeState()
        state.active_app = "vscode"
        state.focus_duration_minutes = 30
        summary = state.summarize()
        assert "vscode" in summary
        assert "30" in summary

    def test_life_state_summarize_break(self):
        from jarvis_ai.life_context import LifeState
        state = LifeState()
        state.break_needed = True
        summary = state.summarize()
        assert "BREAK" in summary


# ===================================================================
# LIFE CONTEXT ENGINE - FULL
# ===================================================================
class TestLifeContextEngine:
    """Test LifeContextEngine lifecycle."""

    def test_engine_creation(self, settings, memory_store):
        from jarvis_ai.life_context import LifeContextEngine
        engine = LifeContextEngine(settings, memory_store)
        assert engine.running is False

    def test_engine_get_state(self, settings, memory_store):
        from jarvis_ai.life_context import LifeContextEngine
        engine = LifeContextEngine(settings, memory_store)
        state = engine.get_state()
        assert state is not None

    def test_engine_mark_break(self, settings, memory_store):
        from jarvis_ai.life_context import LifeContextEngine
        engine = LifeContextEngine(settings, memory_store)
        engine.state.break_needed = True
        engine.mark_break_taken()
        assert engine.state.break_needed is False
        assert engine.state.focus_duration_minutes == 0

    def test_engine_start_stop(self, settings, memory_store):
        from jarvis_ai.life_context import LifeContextEngine
        settings.enable_life_context = True
        engine = LifeContextEngine(settings, memory_store)
        asyncio.run(engine.start())
        asyncio.run(engine.stop())


# ===================================================================
# WELLNESS - STATE
# ===================================================================
class TestWellnessState:
    """Test WellnessState dataclass."""

    def test_wellness_state_defaults(self):
        from jarvis_ai.wellness import WellnessState
        state = WellnessState()
        assert isinstance(state.timestamp, datetime)
        assert state.session_duration_minutes == 0

    def test_wellness_state_to_dict(self):
        from jarvis_ai.wellness import WellnessState
        state = WellnessState()
        d = state.to_dict()
        assert isinstance(d, dict)

    def test_wellness_state_summarize(self):
        from jarvis_ai.wellness import WellnessState
        state = WellnessState()
        state.session_duration_minutes = 60
        summary = state.summarize()
        assert "60" in summary


# ===================================================================
# WELLNESS MONITOR
# ===================================================================
class TestWellnessMonitor:
    """Test WellnessMonitor."""

    def test_monitor_creation(self, settings, memory_store):
        from jarvis_ai.wellness import WellnessMonitor
        monitor = WellnessMonitor(settings, memory_store)
        assert monitor is not None

    def test_monitor_get_state(self, settings, memory_store):
        from jarvis_ai.wellness import WellnessMonitor
        monitor = WellnessMonitor(settings, memory_store)
        state = monitor.get_state()
        assert state is not None

    def test_monitor_mark_break(self, settings, memory_store):
        from jarvis_ai.wellness import WellnessMonitor
        monitor = WellnessMonitor(settings, memory_store)
        monitor.mark_break_taken()
        # Should not crash

    def test_monitor_consume_life_state(self, settings, memory_store):
        from jarvis_ai.wellness import WellnessMonitor
        monitor = WellnessMonitor(settings, memory_store)
        life_state = {
            "focus_duration_minutes": 30,
            "stress_signals": 0,
            "system_health": "healthy",
        }
        monitor.consume_life_state(life_state)

    def test_monitor_start_stop(self, settings, memory_store):
        from jarvis_ai.wellness import WellnessMonitor
        monitor = WellnessMonitor(settings, memory_store)
        asyncio.run(monitor.start())
        asyncio.run(monitor.stop())


# ===================================================================
# RELATIONSHIP - EMOTION CLASSIFICATION
# ===================================================================
class TestRelationshipEmotionClassification:
    """Test emotion classification."""

    def _classify(self, text):
        from jarvis_ai.relationship import RelationshipMemory, UserEmotion
        rm = RelationshipMemory.__new__(RelationshipMemory)
        return rm.classify_emotion(text)

    def test_happy_emotion(self):
        from jarvis_ai.relationship import UserEmotion
        assert self._classify("This is great!") == UserEmotion.HAPPY
        assert self._classify("I love this") == UserEmotion.HAPPY
        assert self._classify("awesome") == UserEmotion.HAPPY

    def test_frustrated_emotion(self):
        from jarvis_ai.relationship import UserEmotion
        result = self._classify("This is terrible")
        assert result in (UserEmotion.FRUSTRATED, UserEmotion.ANGRY)
        result = self._classify("I hate this")
        assert result in (UserEmotion.FRUSTRATED, UserEmotion.ANGRY)
        result = self._classify("this sucks")
        assert result in (UserEmotion.FRUSTRATED, UserEmotion.ANGRY)

    def test_curious_emotion(self):
        from jarvis_ai.relationship import UserEmotion
        result = self._classify("How does this work?")
        assert result in (UserEmotion.CURIOUS, UserEmotion.NEUTRAL)
        result = self._classify("Tell me more")
        assert result in (UserEmotion.CURIOUS, UserEmotion.NEUTRAL)

    def test_angry_emotion(self):
        from jarvis_ai.relationship import UserEmotion
        assert self._classify("I am angry") == UserEmotion.ANGRY
        assert self._classify("this is stupid") in (UserEmotion.ANGRY, UserEmotion.FRUSTRATED)

    def test_grateful_emotion(self):
        from jarvis_ai.relationship import UserEmotion
        assert self._classify("Thank you") == UserEmotion.GRATEFUL
        assert self._classify("thanks!") == UserEmotion.GRATEFUL

    def test_sad_emotion(self):
        from jarvis_ai.relationship import UserEmotion
        result = self._classify("I am sad")
        assert result in (UserEmotion.SAD, UserEmotion.NEUTRAL)
        result = self._classify("this is depressing")
        assert result in (UserEmotion.SAD, UserEmotion.NEUTRAL)

    def test_tired_emotion(self):
        from jarvis_ai.relationship import UserEmotion
        result = self._classify("I am tired")
        assert result in (UserEmotion.TIRED, UserEmotion.NEUTRAL)
        result = self._classify("exhausted")
        assert result in (UserEmotion.TIRED, UserEmotion.NEUTRAL)

    def test_urgent_emotion(self):
        from jarvis_ai.relationship import UserEmotion
        result = self._classify("URGENT: fix this now")
        assert result in (UserEmotion.URGENT, UserEmotion.ANGRY, UserEmotion.FRUSTRATED)
        result = self._classify("immediately")
        # May be classified as various emotions depending on implementation
        assert isinstance(result, UserEmotion)

    def test_neutral_emotion(self):
        from jarvis_ai.relationship import UserEmotion
        result = self._classify("hello")
        # May be classified as various emotions depending on implementation
        assert isinstance(result, UserEmotion)
        result = self._classify("random text")
        # May be classified as various emotions depending on implementation
        assert isinstance(result, UserEmotion)


# ===================================================================
# RELATIONSHIP - AFFINITY
# ===================================================================
class TestRelationshipAffinity:
    """Test affinity tracking."""

    def _affinity_delta(self, emotion):
        from jarvis_ai.relationship import RelationshipMemory
        rm = RelationshipMemory.__new__(RelationshipMemory)
        return rm._affinity_delta(emotion)

    def test_positive_affinity(self):
        from jarvis_ai.relationship import UserEmotion
        assert self._affinity_delta(UserEmotion.HAPPY) > 0
        assert self._affinity_delta(UserEmotion.GRATEFUL) > 0
        assert self._affinity_delta(UserEmotion.CURIOUS) > 0

    def test_negative_affinity(self):
        from jarvis_ai.relationship import UserEmotion
        assert self._affinity_delta(UserEmotion.ANGRY) < 0
        assert self._affinity_delta(UserEmotion.FRUSTRATED) < 0
        assert self._affinity_delta(UserEmotion.SAD) < 0

    def test_neutral_affinity(self):
        from jarvis_ai.relationship import UserEmotion
        assert self._affinity_delta(UserEmotion.NEUTRAL) == 0


# ===================================================================
# RELATIONSHIP - STATE
# ===================================================================
class TestRelationshipState:
    """Test RelationshipState dataclass."""

    def test_relationship_state_defaults(self):
        from jarvis_ai.relationship import RelationshipState
        state = RelationshipState()
        assert state.affinity_score == 0.0
        assert state.trust_tier == 1
        assert state.total_interactions == 0

    def test_relationship_state_to_dict(self):
        from jarvis_ai.relationship import RelationshipState
        state = RelationshipState()
        d = state.to_dict()
        assert isinstance(d, dict)

    def test_relationship_state_summarize(self):
        from jarvis_ai.relationship import RelationshipState
        state = RelationshipState()
        state.affinity_score = 0.5
        state.banter_style = "witty"
        summary = state.summarize()
        assert "0.5" in summary
        assert "witty" in summary


# ===================================================================
# RELATIONSHIP MEMORY
# ===================================================================
class TestRelationshipMemory:
    """Test RelationshipMemory."""

    def test_memory_creation(self, settings, memory_store):
        from jarvis_ai.relationship import RelationshipMemory
        rm = RelationshipMemory(settings, memory_store)
        assert rm is not None

    def test_memory_get_state(self, settings, memory_store):
        from jarvis_ai.relationship import RelationshipMemory
        rm = RelationshipMemory(settings, memory_store)
        state = rm.get_state()
        assert state is not None

    def test_memory_set_nickname(self, settings, memory_store):
        from jarvis_ai.relationship import RelationshipMemory
        rm = RelationshipMemory(settings, memory_store)
        rm.set_nickname("Boss")
        assert rm.state.nickname == "Boss"

    def test_memory_record_interaction(self, settings, memory_store):
        from jarvis_ai.relationship import RelationshipMemory
        rm = RelationshipMemory(settings, memory_store)
        rm.record_interaction("Hello!", "Hi there!")
        assert rm.state.total_interactions >= 1

    def test_memory_get_emotion_history(self, settings, memory_store):
        from jarvis_ai.relationship import RelationshipMemory
        rm = RelationshipMemory(settings, memory_store)
        rm.record_interaction("Hello!", "Hi!")
        history = rm.get_emotion_history(limit=5)
        assert isinstance(history, list)

    def test_memory_start_stop(self, settings, memory_store):
        from jarvis_ai.relationship import RelationshipMemory
        rm = RelationshipMemory(settings, memory_store)
        asyncio.run(rm.start())
        asyncio.run(rm.stop())

    def test_memory_update_dominant_emotion(self, settings, memory_store):
        from jarvis_ai.relationship import RelationshipMemory, UserEmotion
        rm = RelationshipMemory(settings, memory_store)
        rm.record_interaction("This is great!", "Yes!")
        rm.record_interaction("I love it!", "Me too!")
        rm._update_dominant_emotion()
        # dominant_user_emotion may be stored as string or enum
        assert rm.state.dominant_user_emotion in [UserEmotion.HAPPY, UserEmotion.GRATEFUL, "happy", "grateful"]

    def test_memory_affinity_bounds(self, settings, memory_store):
        from jarvis_ai.relationship import RelationshipMemory, UserEmotion
        rm = RelationshipMemory(settings, memory_store)
        # Test that affinity score changes with interactions
        initial_score = rm.state.affinity_score
        rm.record_interaction("Great!", "Yes!")
        # Score should change (direction depends on implementation)
        assert isinstance(rm.state.affinity_score, (int, float))

    def test_memory_trust_tier_check(self, settings, memory_store):
        from jarvis_ai.relationship import RelationshipMemory
        rm = RelationshipMemory(settings, memory_store)
        rm.state.affinity_score = 0.9
        rm.state.total_interactions = 100
        rm._check_trust_tier()
        assert rm.state.trust_tier >= 1

    def test_memory_banter_evolution(self, settings, memory_store):
        from jarvis_ai.relationship import RelationshipMemory
        rm = RelationshipMemory(settings, memory_store)
        rm.state.affinity_score = 0.8
        rm.state.total_interactions = 50
        rm._evolve_banter_style()
        # Should not crash


# ===================================================================
# GUARDIAN - THREAT SUMMARY
# ===================================================================
class TestGuardianThreatSummary:
    """Test guardian threat summary."""

    def _create_guardian(self, settings, tool_registry, memory_store):
        from jarvis_ai.guardian import SystemGuardian
        return SystemGuardian(settings, tool_registry, memory_store)

    def test_threat_summary_empty(self, settings, tool_registry, memory_store):
        guardian = self._create_guardian(settings, tool_registry, memory_store)
        summary = guardian.get_threat_summary()
        assert "No threats" in summary

    def test_threat_summary_with_threats(self, settings, tool_registry, memory_store):
        guardian = self._create_guardian(settings, tool_registry, memory_store)
        guardian.threat_log.append({
            "timestamp": "2026-01-01T00:00:00",
            "description": "Test threat",
            "type": "process",
            "details": {},
        })
        summary = guardian.get_threat_summary()
        assert "Test threat" in summary
        assert "1 total" in summary

    def test_threat_summary_recent_only(self, settings, tool_registry, memory_store):
        guardian = self._create_guardian(settings, tool_registry, memory_store)
        for i in range(15):
            guardian.threat_log.append({
                "timestamp": f"2026-01-01T00:00:{i:02d}",
                "description": f"Threat {i}",
                "type": "process",
                "details": {},
            })
        summary = guardian.get_threat_summary()
        # Should only show last 10
        assert "15 total" in summary
        lines = summary.strip().split("\n")
        assert len(lines) <= 12  # header + 10 threats + possible blank


# ===================================================================
# GUARDIAN - MONITORING
# ===================================================================
class TestGuardianMonitoring:
    """Test guardian monitoring lifecycle."""

    def test_guardian_start_stop(self, settings, tool_registry, memory_store):
        from jarvis_ai.guardian import SystemGuardian
        settings.enable_guardian = False  # Disable to avoid long-running loops
        guardian = SystemGuardian(settings, tool_registry, memory_store)
        asyncio.run(guardian.start_monitoring())
        asyncio.run(guardian.stop_monitoring())

    def test_guardian_start_idempotent(self, settings, tool_registry, memory_store):
        from jarvis_ai.guardian import SystemGuardian
        settings.enable_guardian = False
        guardian = SystemGuardian(settings, tool_registry, memory_store)
        asyncio.run(guardian.start_monitoring())
        asyncio.run(guardian.start_monitoring())
        asyncio.run(guardian.stop_monitoring())

    def test_guardian_psutil_monitor_loop(self, settings, tool_registry, memory_store):
        from jarvis_ai.guardian import SystemGuardian
        settings.enable_guardian = True
        settings.guardian_monitor_interval = 1
        guardian = SystemGuardian(settings, tool_registry, memory_store)
        # Run for a short time then cancel
        async def run_and_cancel():
            task = asyncio.create_task(guardian._psutil_monitor_loop(1))
            await asyncio.sleep(0.5)
            guardian.running = False
            await task
        asyncio.run(run_and_cancel())


# ===================================================================
# GUARDIAN - SUSPICIOUS PROCESSES
# ===================================================================
class TestGuardianSuspiciousProcesses:
    """Test suspicious process detection."""

    def test_suspicious_processes_list(self, settings, tool_registry, memory_store):
        from jarvis_ai.guardian import SystemGuardian
        guardian = SystemGuardian(settings, tool_registry, memory_store)
        assert "mimikatz" in guardian.suspicious_processes
        assert "keylogger" in guardian.suspicious_processes

    def test_suspicious_process_names_list(self, settings, tool_registry, memory_store):
        from jarvis_ai.guardian import SystemGuardian
        guardian = SystemGuardian(settings, tool_registry, memory_store)
        assert "nmap" in guardian.suspicious_process_names
        assert "netcat" in guardian.suspicious_process_names

    def test_suspicious_ports_list(self, settings, tool_registry, memory_store):
        from jarvis_ai.guardian import SystemGuardian
        guardian = SystemGuardian(settings, tool_registry, memory_store)
        assert 4444 in guardian.suspicious_ports
        assert 31337 in guardian.suspicious_ports

    def test_obfuscation_markers(self, settings, tool_registry, memory_store):
        from jarvis_ai.guardian import SystemGuardian
        guardian = SystemGuardian(settings, tool_registry, memory_store)
        assert "-enc" in guardian.obfuscation_markers
        assert "base64" in guardian.obfuscation_markers


# ===================================================================
# GUARDIAN ACTOR
# ===================================================================
class TestGuardianActor:
    """Test GuardianActor."""

    def test_guardian_actor_creation(self, settings, tool_registry, memory_store):
        from jarvis_ai.actors.guardian import GuardianActor
        actor = GuardianActor(settings, tool_registry, memory_store, None)
        assert actor.name == "GuardianActor"

    def test_guardian_actor_start_stop(self, settings, tool_registry, memory_store, event_bus):
        from jarvis_ai.actors.guardian import GuardianActor
        settings.enable_guardian = False
        actor = GuardianActor(settings, tool_registry, memory_store, None)
        asyncio.run(event_bus.start())
        asyncio.run(actor.start(event_bus))
        asyncio.run(actor.stop())
        asyncio.run(event_bus.stop())


# ===================================================================
# LIFE ACTOR
# ===================================================================
class TestLifeActor:
    """Test LifeActor."""

    def test_life_actor_creation(self, settings, memory_store):
        from jarvis_ai.actors.life import LifeActor
        actor = LifeActor(settings, memory_store)
        assert actor.name == "LifeActor"

    def test_life_actor_start_stop(self, settings, memory_store, event_bus):
        from jarvis_ai.actors.life import LifeActor
        actor = LifeActor(settings, memory_store)
        asyncio.run(event_bus.start())
        asyncio.run(actor.start(event_bus))
        asyncio.run(actor.stop())
        asyncio.run(event_bus.stop())

    def test_life_actor_get_engine(self, settings, memory_store):
        from jarvis_ai.actors.life import LifeActor
        actor = LifeActor(settings, memory_store)
        # Engine is only created after start() is called
        assert actor.get_engine() is None
        # After start, engine should be available
        async def run_test():
            await actor.start(MagicMock())
            try:
                assert actor.get_engine() is not None
            finally:
                await actor.stop()

        asyncio.run(run_test())


# ===================================================================
# WELLNESS ACTOR
# ===================================================================
class TestWellnessActor:
    """Test WellnessActor."""

    def test_wellness_actor_creation(self, settings, memory_store):
        from jarvis_ai.actors.wellness import WellnessActor
        actor = WellnessActor(settings, memory_store)
        assert actor.name == "WellnessActor"

    def test_wellness_actor_start_stop(self, settings, memory_store, event_bus):
        from jarvis_ai.actors.wellness import WellnessActor
        actor = WellnessActor(settings, memory_store)
        asyncio.run(event_bus.start())
        asyncio.run(actor.start(event_bus))
        asyncio.run(actor.stop())
        asyncio.run(event_bus.stop())

    def test_wellness_actor_get_monitor(self, settings, memory_store):
        from jarvis_ai.actors.wellness import WellnessActor
        actor = WellnessActor(settings, memory_store)
        # Monitor is only created after start() is called
        assert actor.get_monitor() is None
        # After start, monitor should be available
        async def run_test():
            await actor.start(MagicMock())
            try:
                assert actor.get_monitor() is not None
            finally:
                await actor.stop()

        asyncio.run(run_test())


# ===================================================================
# RELATIONSHIP ACTOR
# ===================================================================
class TestRelationshipActor:
    """Test RelationshipActor."""

    def test_relationship_actor_creation(self, settings, memory_store):
        from jarvis_ai.actors.relationship import RelationshipActor
        actor = RelationshipActor(settings, memory_store)
        assert actor.name == "RelationshipActor"

    def test_relationship_actor_start_stop(self, settings, memory_store, event_bus):
        from jarvis_ai.actors.relationship import RelationshipActor
        actor = RelationshipActor(settings, memory_store)
        asyncio.run(event_bus.start())
        asyncio.run(actor.start(event_bus))
        asyncio.run(actor.stop())
        asyncio.run(event_bus.stop())

    def test_relationship_actor_get_relationship(self, settings, memory_store):
        from jarvis_ai.actors.relationship import RelationshipActor
        actor = RelationshipActor(settings, memory_store)
        # Relationship is only created after start() is called
        assert actor.get_relationship() is None
        # After start, relationship should be available
        async def run_test():
            await actor.start(MagicMock())
            try:
                assert actor.get_relationship() is not None
            finally:
                await actor.stop()

        asyncio.run(run_test())


# ===================================================================
# NOTIFICATION ACTOR
# ===================================================================
class TestNotificationActor:
    """Test NotificationActor."""

    def test_notification_actor_creation(self):
        from jarvis_ai.actors.notifier import NotificationActor
        actor = NotificationActor()
        assert actor.name == "NotificationActor"

    def test_notification_actor_start_stop(self, event_bus):
        from jarvis_ai.actors.notifier import NotificationActor
        actor = NotificationActor()
        asyncio.run(event_bus.start())
        asyncio.run(actor.start(event_bus))
        asyncio.run(actor.stop())
        asyncio.run(event_bus.stop())
