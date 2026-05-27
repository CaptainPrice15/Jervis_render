from __future__ import annotations
from jarvis_ai.system_logger import trace_class

import asyncio
import logging
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Dict, List, Optional

try:
    import psutil
    PSUTIL_AVAILABLE = True
except ImportError:
    PSUTIL_AVAILABLE = False

from jarvis_ai.config import Settings
from jarvis_ai.interfaces.memory import IMemoryStore

logger = logging.getLogger(__name__)


@trace_class
class EyeStrainRisk(Enum):
    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"


@trace_class
class StressLevel(Enum):
    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"


@trace_class
class BurnoutRisk(Enum):
    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"


@dataclass(slots=True)
@trace_class
class WellnessState:
    timestamp: datetime = field(default_factory=datetime.now)
    session_duration_minutes: int = 0
    total_screen_today_minutes: int = 0
    break_count_today: int = 0
    continuous_screen_minutes: int = 0
    eye_strain_risk: str = EyeStrainRisk.LOW.value
    sleep_advisory: str = ""
    stress_level: str = StressLevel.LOW.value
    burnout_risk: str = BurnoutRisk.LOW.value
    wellness_score: float = 1.0
    breaks_missed: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "timestamp": self.timestamp.isoformat(),
            "session_duration_minutes": self.session_duration_minutes,
            "total_screen_today_minutes": self.total_screen_today_minutes,
            "break_count_today": self.break_count_today,
            "continuous_screen_minutes": self.continuous_screen_minutes,
            "eye_strain_risk": self.eye_strain_risk,
            "sleep_advisory": self.sleep_advisory,
            "stress_level": self.stress_level,
            "burnout_risk": self.burnout_risk,
            "wellness_score": round(self.wellness_score, 2),
            "breaks_missed": self.breaks_missed,
        }

    def summarize(self) -> str:
        parts = [
            f"Session: {self.session_duration_minutes}min",
            f"Screen today: {self.total_screen_today_minutes}min",
            f"Breaks: {self.break_count_today} taken, {self.breaks_missed} missed",
            f"Eyes: {self.eye_strain_risk} risk",
            f"Stress: {self.stress_level} | Burnout risk: {self.burnout_risk}",
            f"Wellness: {round(self.wellness_score * 100)}%",
        ]
        if self.sleep_advisory:
            parts.append(f"Sleep: {self.sleep_advisory}")
        return " | ".join(parts)


@trace_class
class WellnessMonitor:
    """
    P5.2 Wellness Guardian — monitors screen time, eye strain, sleep hygiene,
    stress, and burnout risk. Complements the LifeContext engine with
    health-focused metrics and proactive alerting.
    """

    def __init__(self, settings: Settings, memory: IMemoryStore, bus=None):
        self.settings = settings
        self.memory = memory
        self.bus = bus
        self.state = WellnessState()
        self.running = False
        self._loop_task: Optional[asyncio.Task] = None

        # Internal tracking
        self._session_start: datetime = datetime.now()
        self._last_break_time: Optional[datetime] = None
        self._last_eye_break_time: Optional[datetime] = None
        self._day_start: datetime = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        self._total_screen_minutes_today: int = 0
        self._break_count: int = 0
        self._breaks_missed: int = 0
        self._break_due_emitted: bool = False
        self._eye_strain_emitted: bool = False
        self._sleep_advisory_emitted: bool = False
        self._burnout_emitted: bool = False
        self._last_life_state: Dict[str, Any] = {}

        # Thresholds
        self.pomodoro_work_minutes: int = getattr(settings, 'wellness_work_interval', 25)
        self.eye_strain_interval_minutes: int = 20
        self.burnout_stress_threshold: int = 3  # stress signals within window
        self.burnout_session_hours: float = 6.0
        self.sleep_wind_down_hour: int = 21
        self.sleep_strict_hour: int = 23

    async def start(self):
        if self.running:
            return
        self.running = True
        self._session_start = datetime.now()
        self._day_start = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        # Restore today's counters from memory if available
        self._restore_state()
        logger.info("WellnessMonitor started.")
        self._loop_task = asyncio.create_task(self._monitor_loop())

    async def stop(self):
        self.running = False
        if self._loop_task:
            self._loop_task.cancel()
            try:
                await self._loop_task
            except asyncio.CancelledError:
                pass
        self._persist_state()
        logger.info("WellnessMonitor stopped.")

    def consume_life_state(self, life_state: Dict[str, Any]):
        """Receive latest LifeState snapshot for enrichment."""
        self._last_life_state = life_state

    def mark_break_taken(self):
        """Called when user acknowledges a break."""
        now = datetime.now()
        self._session_start = now
        self._last_break_time = now
        self._last_eye_break_time = now
        self._break_count += 1
        self._break_due_emitted = False
        self._eye_strain_emitted = False
        # Reset burnoud emission flags if break was overdue
        if self.state.breaks_missed > 0:
            self._breaks_missed += self.state.breaks_missed
        logger.info(f"Wellness: break taken (#{self._break_count} today)")

    def get_state(self) -> WellnessState:
        return self.state

    def _restore_state(self):
        day_key = f"wellness_{self._day_start.date().isoformat()}"
        saved = self.memory.context.get(day_key)
        if saved and isinstance(saved, dict):
            self._total_screen_minutes_today = saved.get("total_minutes", 0)
            self._break_count = saved.get("break_count", 0)
            self._breaks_missed = saved.get("breaks_missed", 0)
            logger.debug(f"Wellness: restored state for {day_key}")

    def _persist_state(self):
        day_key = f"wellness_{self._day_start.date().isoformat()}"
        self.memory.set_context_value(day_key, {
            "total_minutes": self._total_screen_minutes_today,
            "break_count": self._break_count,
            "breaks_missed": self._breaks_missed,
        })

    async def _monitor_loop(self):
        interval = getattr(self.settings, 'wellness_monitor_interval', 60)
        while self.running:
            try:
                await self._evaluate()
                await asyncio.sleep(interval)
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"WellnessMonitor loop error: {e}")
                await asyncio.sleep(interval)

    async def _evaluate(self):
        now = datetime.now()

        # Reset day counter at midnight
        if now.date() > self._day_start.date():
            self._persist_state()
            self._day_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
            self._total_screen_minutes_today = 0
            self._break_count = 0
            self._breaks_missed = 0
            self._break_due_emitted = False
            self._eye_strain_emitted = False
            self._sleep_advisory_emitted = False
            self._burnout_emitted = False
            self._session_start = now

        # Calculate durations
        session_min = int((now - self._session_start).total_seconds() / 60)
        self._total_screen_minutes_today += 1  # one minute per tick

        continuous_min = session_min
        if self._last_break_time:
            continuous_min = int((now - self._last_break_time).total_seconds() / 60)
        self.state.continuous_screen_minutes = continuous_min

        # 1. Break reminder (Pomodoro-style)
        break_due = continuous_min >= self.pomodoro_work_minutes
        if break_due and not self._break_due_emitted:
            self._break_due_emitted = True
            await self._emit_event("wellness.break_due", {
                "session_minutes": session_min,
                "continuous_minutes": continuous_min,
                "breaks_today": self._break_count,
                "message": f"You have been working for {continuous_min} minutes. Time for a short break."
            })

        # 2. Eye strain risk (20-20-20 rule)
        last_eye_break = self._last_eye_break_time or self._session_start
        eye_minutes = int((now - last_eye_break).total_seconds() / 60)
        if eye_minutes >= self.eye_strain_interval_minutes * 2:
            self.state.eye_strain_risk = EyeStrainRisk.HIGH.value
            if not self._eye_strain_emitted:
                self._eye_strain_emitted = True
                await self._emit_event("wellness.eye_strain_alert", {
                    "continuous_minutes": eye_minutes,
                    "risk": "high",
                    "message": "You haven't looked away from the screen in a while. Try the 20-20-20 rule."
                })
        elif eye_minutes >= self.eye_strain_interval_minutes:
            self.state.eye_strain_risk = EyeStrainRisk.MODERATE.value
        else:
            self.state.eye_strain_risk = EyeStrainRisk.LOW.value

        # 3. Sleep advisory
        hour = now.hour
        advisory = ""
        if hour >= self.sleep_strict_hour:
            advisory = "sleep_now"
        elif hour >= self.sleep_wind_down_hour:
            advisory = "wind_down"
        self.state.sleep_advisory = advisory
        if advisory and not self._sleep_advisory_emitted:
            self._sleep_advisory_emitted = True
            if advisory == "sleep_now":
                await self._emit_event("wellness.sleep_advisory", {
                    "advisory": "sleep_now",
                    "hour": hour,
                    "message": f"It is {hour}:00. Consider wrapping up and getting some rest."
                })
            elif advisory == "wind_down":
                await self._emit_event("wellness.sleep_advisory", {
                    "advisory": "wind_down",
                    "hour": hour,
                    "message": "Evening is setting in. Perhaps start winding down?"
                })

        # 4. Stress & burnout risk
        stress_signals = self._last_life_state.get("stress_signals", 0)
        session_hours = session_min / 60.0
        if stress_signals >= self.burnout_stress_threshold or session_hours >= self.burnout_session_hours:
            self.state.stress_level = StressLevel.HIGH.value
            if session_hours >= self.burnout_session_hours:
                self.state.burnout_risk = BurnoutRisk.HIGH.value
            else:
                self.state.burnout_risk = BurnoutRisk.MODERATE.value
            if not self._burnout_emitted and (stress_signals >= self.burnout_stress_threshold):
                self._burnout_emitted = True
                await self._emit_event("wellness.stress_alert", {
                    "stress_signals": stress_signals,
                    "session_hours": round(session_hours, 1),
                    "message": "I am detecting elevated stress levels. Would you like me to simplify your environment?"
                })
        else:
            self.state.stress_level = StressLevel.LOW.value
            self.state.burnout_risk = BurnoutRisk.LOW.value
            self._burnout_emitted = False

        # 5. Wellness score calculation
        score = 1.0
        # Deduct for long continuous screen
        if continuous_min > 120:
            score -= 0.2
        elif continuous_min > 60:
            score -= 0.1
        # Deduct for high stress
        if self.state.stress_level == StressLevel.HIGH.value:
            score -= 0.15
        elif self.state.stress_level == StressLevel.MODERATE.value:
            score -= 0.05
        # Deduct for eye strain
        if self.state.eye_strain_risk == EyeStrainRisk.HIGH.value:
            score -= 0.1
        elif self.state.eye_strain_risk == EyeStrainRisk.MODERATE.value:
            score -= 0.05
        # Deduct for missed breaks
        score -= min(0.15, self._breaks_missed * 0.03)
        # Boost for taking breaks
        score += min(0.1, self._break_count * 0.02)
        # Late-night penalty
        if hour >= 23:
            score -= 0.1
        elif hour >= 22:
            score -= 0.05
        self.state.wellness_score = max(0.1, min(1.0, score))

        # 6. Update state
        self.state.timestamp = now
        self.state.session_duration_minutes = session_min
        self.state.total_screen_today_minutes = self._total_screen_minutes_today
        self.state.break_count_today = self._break_count
        self.state.breaks_missed = self._breaks_missed

        self._persist_state()

    async def _emit_event(self, topic: str, data: Dict[str, Any]):
        if self.bus:
            try:
                await self.bus.emit(topic, "wellness", data)
            except Exception as e:
                logger.error(f"Failed to emit {topic}: {e}")
        logger.info(f"Wellness: {topic} -> {data.get('message', '')}")
