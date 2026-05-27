from __future__ import annotations
from jarvis_ai.system_logger import trace_class

import asyncio
import logging
import os
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple

try:
    import pygetwindow as gw
    PYGETWINDOW_AVAILABLE = True
except ImportError:
    PYGETWINDOW_AVAILABLE = False

try:
    import psutil
    PSUTIL_AVAILABLE = True
except ImportError:
    PSUTIL_AVAILABLE = False

from jarvis_ai.config import Settings
from jarvis_ai.interfaces.memory import IMemoryStore

logger = logging.getLogger(__name__)


@trace_class
class TimeOfDay(Enum):
    MORNING_ROUTINE = "morning_routine"
    DEEP_WORK = "deep_work"
    LUNCH = "lunch"
    AFTERNOON = "afternoon"
    EVENING = "evening"
    WIND_DOWN = "wind_down"
    NIGHT = "night"


@trace_class
class DayType(Enum):
    WEEKDAY = "weekday"
    WEEKEND = "weekend"


@trace_class
class CognitiveLoad(Enum):
    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"


@trace_class
class SystemHealth(Enum):
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    CRITICAL = "critical"


@trace_class
class SocialContext(Enum):
    ALONE = "alone"
    IN_MEETING = "in_meeting"
    ON_CALL = "on_call"
    COLLABORATING = "collaborating"
    PRESENTING = "presenting"


@dataclass(slots=True)
@trace_class
class LifeState:
    """A multi-dimensional snapshot of the user's current life context."""
    timestamp: datetime = field(default_factory=datetime.now)
    time_of_day: str = TimeOfDay.DEEP_WORK.value
    day_type: str = DayType.WEEKDAY.value
    active_project: str = ""
    active_app: str = ""
    cognitive_load: str = CognitiveLoad.MODERATE.value
    focus_duration_minutes: int = 0
    recent_window_switches: int = 0
    stress_signals: int = 0
    system_health: str = SystemHealth.HEALTHY.value
    social_context: str = SocialContext.ALONE.value
    session_duration_minutes: int = 0
    break_needed: bool = False
    last_break_minutes_ago: int = 0
    uptime_hours: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "timestamp": self.timestamp.isoformat(),
            "time_of_day": self.time_of_day,
            "day_type": self.day_type,
            "active_project": self.active_project,
            "active_app": self.active_app,
            "cognitive_load": self.cognitive_load,
            "focus_duration_minutes": self.focus_duration_minutes,
            "recent_window_switches": self.recent_window_switches,
            "stress_signals": self.stress_signals,
            "system_health": self.system_health,
            "social_context": self.social_context,
            "session_duration_minutes": self.session_duration_minutes,
            "break_needed": self.break_needed,
            "last_break_minutes_ago": self.last_break_minutes_ago,
            "uptime_hours": self.uptime_hours,
        }

    def summarize(self) -> str:
        parts = [
            f"Time: {self.time_of_day} ({self.day_type})",
            f"Focus: {self.focus_duration_minutes}min on '{self.active_project or self.active_app}'",
            f"Cognitive load: {self.cognitive_load}",
            f"Stress signals: {self.stress_signals}",
            f"Social: {self.social_context}",
        ]
        if self.break_needed:
            parts.append("BREAK RECOMMENDED")
        return " | ".join(parts)


@trace_class
class LifeContextEngine:
    """
    The anticipatory layer that continuously builds a LifeState snapshot.
    Bridges the gap between passive tool and proactive companion.
    """

    def __init__(self, settings: Settings, memory: IMemoryStore, bus=None):
        self.settings = settings
        self.memory = memory
        self.bus = bus
        self.state = LifeState()
        self.running = False
        self._loop_task: Optional[asyncio.Task] = None

        # Historical buffers for pattern detection
        self._window_history: deque[Tuple[datetime, str]] = deque(maxlen=50)
        self._stress_events: deque[datetime] = deque(maxlen=20)
        self._last_window_title: str = ""
        self._last_window_time: datetime = datetime.now()
        self._focus_start_time: Optional[datetime] = None
        self._last_break_time: Optional[datetime] = None
        self._session_start: datetime = datetime.now()
        self._guardian_threat_count: int = 0
        self._last_state_dict: Dict[str, Any] = {}

        # Thresholds
        self.switch_window_minutes = 5
        self.deep_focus_minutes = 20
        self.break_interval_minutes = 90
        self.high_load_window_switches = 8  # per 5 minutes
        self.moderate_load_window_switches = 3

    async def start(self):
        if self.running:
            return
        self.running = True
        self._session_start = datetime.now()
        # Do an immediate evaluation so state is available for startup greeting
        await self._evaluate()
        logger.info("LifeContextEngine started.")
        self._loop_task = asyncio.create_task(self._monitor_loop())

    async def stop(self):
        self.running = False
        if self._loop_task:
            self._loop_task.cancel()
            try:
                await self._loop_task
            except asyncio.CancelledError:
                pass
        logger.info("LifeContextEngine stopped.")

    def get_state(self) -> LifeState:
        return self.state

    def mark_break_taken(self):
        self._last_break_time = datetime.now()
        self.state.break_needed = False
        self.state.focus_duration_minutes = 0
        self._focus_start_time = None
        logger.info("LifeContext: break acknowledged.")

    def record_stress_signal(self, source: str = "unknown"):
        now = datetime.now()
        self._stress_events.append(now)
        self._guardian_threat_count += 1
        logger.debug(f"LifeContext: stress signal from {source}")

    async def _monitor_loop(self):
        interval = getattr(self.settings, 'life_context_interval', 30)
        while self.running:
            try:
                await self._evaluate()
                await asyncio.sleep(interval)
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"LifeContextEngine loop error: {e}")
                await asyncio.sleep(interval)

    async def _evaluate(self):
        now = datetime.now()

        # 1. Time classification
        time_of_day = self._classify_time_of_day(now)
        day_type = DayType.WEEKEND if now.weekday() >= 5 else DayType.WEEKDAY

        # 2. Ambient context (window/app tracking)
        active_app, project = self._get_active_app_and_project()

        # 3. Track window switches
        window_switches = self._track_window_changes(now, active_app)

        # 4. Cognitive load estimation
        cognitive_load = self._estimate_cognitive_load(window_switches)

        # 5. Focus session tracking
        focus_duration = self._calculate_focus_duration(now, active_app)

        # 6. Stress signal aggregation
        stress_signals = self._aggregate_stress_signals()

        # 7. System health
        system_health = self._check_system_health()

        # 8. Social context inference
        social_context = self._infer_social_context(active_app)

        # 9. Session & break metrics
        session_duration = int((now - self._session_start).total_seconds() / 60)
        last_break_ago = self._minutes_since(self._last_break_time, now)
        break_needed = (
            focus_duration >= self.break_interval_minutes
            or last_break_ago >= self.break_interval_minutes
        )

        # 10. Uptime
        uptime_hours = self._get_system_uptime_hours()

        new_state = LifeState(
            timestamp=now,
            time_of_day=time_of_day.value,
            day_type=day_type.value,
            active_project=project,
            active_app=active_app,
            cognitive_load=cognitive_load.value,
            focus_duration_minutes=focus_duration,
            recent_window_switches=window_switches,
            stress_signals=stress_signals,
            system_health=system_health.value,
            social_context=social_context.value,
            session_duration_minutes=session_duration,
            break_needed=break_needed,
            last_break_minutes_ago=last_break_ago,
            uptime_hours=uptime_hours,
        )

        # Detect significant changes (debounced)
        delta = self._compute_delta(new_state)
        old_stress = self.state.stress_signals
        if delta:
            self.state = new_state
            await self._emit_state_change(new_state, delta)
            # Persist notable state shifts to memory
            if stress_signals > old_stress or break_needed:
                self.memory.add_fact(
                    f"Life context shift: {new_state.summarize()}",
                    source="life_context"
                )
        else:
            # Still update internal state silently for continuity
            self.state = new_state

    def _classify_time_of_day(self, dt: datetime) -> TimeOfDay:
        hour = dt.hour
        if 5 <= hour < 8:
            return TimeOfDay.MORNING_ROUTINE
        elif 8 <= hour < 12:
            return TimeOfDay.DEEP_WORK
        elif 12 <= hour < 14:
            return TimeOfDay.LUNCH
        elif 14 <= hour < 18:
            return TimeOfDay.AFTERNOON
        elif 18 <= hour < 21:
            return TimeOfDay.EVENING
        elif 21 <= hour < 23:
            return TimeOfDay.WIND_DOWN
        else:
            return TimeOfDay.NIGHT

    def _get_active_app_and_project(self) -> Tuple[str, str]:
        if not PYGETWINDOW_AVAILABLE or os.name != 'nt':
            return ("", "")

        try:
            active = gw.getActiveWindow()
            if not active or not active.title:
                return (self._last_window_title, "")

            title = active.title.strip()
            app = self._extract_app_name(title)
            project = self._extract_project(title)
            return (app, project)
        except Exception:
            return (self._last_window_title, "")

    def _extract_app_name(self, title: str) -> str:
        lowered = title.lower()
        if "visual studio code" in lowered or "vscode" in lowered:
            return "vscode"
        if any(b in lowered for b in ["chrome", "brave", "edge", "firefox", "safari"]):
            return "browser"
        if "powershell" in lowered or "cmd" in lowered or "terminal" in lowered or "command prompt" in lowered:
            return "terminal"
        if "zoom" in lowered:
            return "zoom"
        if "teams" in lowered:
            return "teams"
        if "outlook" in lowered or "mail" in lowered:
            return "email"
        if "spotify" in lowered or "music" in lowered:
            return "music"
        if "discord" in lowered or "slack" in lowered or "telegram" in lowered:
            return "messaging"
        if "notepad" in lowered or "obsidian" in lowered or "onenote" in lowered:
            return "notes"
        # Fallback: last word after dash
        parts = title.split(" - ")
        return parts[-1].strip() if parts else "unknown"

    def _extract_project(self, title: str) -> str:
        # Heuristic: first segment before dash is usually the file or page
        parts = title.split(" - ")
        if not parts:
            return ""
        candidate = parts[0].strip()
        # Ignore generic tab names
        generic = {"new tab", "home", "settings", "inbox", "untitled"}
        if candidate.lower() in generic:
            return ""
        return candidate

    def _track_window_changes(self, now: datetime, current_app: str) -> int:
        if current_app and current_app != self._last_window_title:
            self._window_history.append((now, current_app))
            self._last_window_title = current_app
            self._last_window_time = now

        # Count switches in last 5 minutes
        cutoff = now - timedelta(minutes=5)
        recent = [t for t, _ in self._window_history if t >= cutoff]
        return len(recent)

    def _estimate_cognitive_load(self, recent_switches: int) -> CognitiveLoad:
        if recent_switches >= self.high_load_window_switches:
            return CognitiveLoad.HIGH
        if recent_switches >= self.moderate_load_window_switches:
            return CognitiveLoad.MODERATE
        return CognitiveLoad.LOW

    def _calculate_focus_duration(self, now: datetime, current_app: str) -> int:
        # If same app for a while, we are in focus
        if not current_app:
            self._focus_start_time = None
            return 0

        time_on_app = int((now - self._last_window_time).total_seconds() / 60)

        if self._focus_start_time is None:
            if time_on_app >= 1:
                self._focus_start_time = self._last_window_time
            return 0

        # Reset focus if app changed significantly or user has been idle
        if current_app != self._last_window_title and time_on_app < 1:
            self._focus_start_time = None
            return 0

        duration = int((now - self._focus_start_time).total_seconds() / 60)
        return max(0, duration)

    def _aggregate_stress_signals(self) -> int:
        # Expire stress signals older than 30 minutes
        cutoff = datetime.now() - timedelta(minutes=30)
        while self._stress_events and self._stress_events[0] < cutoff:
            self._stress_events.popleft()
        return len(self._stress_events)

    def _check_system_health(self) -> SystemHealth:
        if not PSUTIL_AVAILABLE:
            return SystemHealth.HEALTHY

        try:
            cpu = psutil.cpu_percent(interval=0.1)
            mem = psutil.virtual_memory().percent
            if cpu > 90 or mem > 95:
                return SystemHealth.CRITICAL
            if cpu > 70 or mem > 85:
                return SystemHealth.DEGRADED
            return SystemHealth.HEALTHY
        except Exception:
            return SystemHealth.HEALTHY

    def _infer_social_context(self, active_app: str) -> SocialContext:
        if not PYGETWINDOW_AVAILABLE or os.name != 'nt':
            return SocialContext.ALONE

        try:
            active = gw.getActiveWindow()
            if not active:
                return SocialContext.ALONE
            title = active.title.lower()

            meeting_apps = {"zoom", "teams", "meet", "webex", "skype"}
            if active_app.lower() in meeting_apps or any(a in title for a in meeting_apps):
                if "meeting" in title or "call" in title or "ongoing" in title:
                    return SocialContext.IN_MEETING
                return SocialContext.ON_CALL

            if "powerpoint" in title or "presentation" in title or "slide" in title:
                if "present" in title or "slideshow" in title:
                    return SocialContext.PRESENTING

            if "collaborat" in title or "shared" in title or "live share" in title:
                return SocialContext.COLLABORATING

            return SocialContext.ALONE
        except Exception:
            return SocialContext.ALONE

    def _minutes_since(self, past_time: Optional[datetime], now: datetime) -> int:
        if past_time is None:
            return int((now - self._session_start).total_seconds() / 60)
        return int((now - past_time).total_seconds() / 60)

    def _get_system_uptime_hours(self) -> float:
        if not PSUTIL_AVAILABLE:
            return 0.0
        try:
            boot_time = datetime.fromtimestamp(psutil.boot_time())
            return (datetime.now() - boot_time).total_seconds() / 3600
        except Exception:
            return 0.0

    def _compute_delta(self, new_state: LifeState) -> List[str]:
        """Return list of changed fields if significant; empty list if no notable change."""
        changes = []
        old = self._last_state_dict

        if not old:
            # First run: report only key dimensions
            changes = ["initialized"]
            self._last_state_dict = new_state.to_dict()
            return changes

        significant_fields = {
            "time_of_day", "cognitive_load", "system_health",
            "social_context", "stress_signals", "break_needed",
            "active_app", "active_project"
        }

        for field_name in significant_fields:
            old_val = old.get(field_name)
            new_val = getattr(new_state, field_name)
            if old_val != new_val:
                changes.append(f"{field_name}: {old_val} -> {new_val}")

        # Special: deep focus milestone
        old_focus = old.get("focus_duration_minutes", 0)
        if old_focus < self.deep_focus_minutes <= new_state.focus_duration_minutes:
            changes.append(f"deep_focus_achieved: {new_state.focus_duration_minutes}min")

        # Special: break recommendation edge
        if not old.get("break_needed") and new_state.break_needed:
            changes.append("break_recommended")

        if changes:
            self._last_state_dict = new_state.to_dict()
        return changes

    async def _emit_state_change(self, state: LifeState, delta: List[str]):
        if self.bus:
            try:
                await self.bus.emit("life.state_changed", "life_context", {
                    "state": state.to_dict(),
                    "delta": delta,
                })
            except Exception as e:
                logger.error(f"Failed to emit life state change: {e}")

        logger.info(f"LifeContext: {' | '.join(delta)}")
