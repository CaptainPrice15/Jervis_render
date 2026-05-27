"""Tests for agent health monitoring components.

This module contains unit tests for HealthStatus, HealthMetrics, DegradationEvent,
and AgentHealthRecord classes.

Validates: Requirements 9.1, 9.2, 9.3
"""
from __future__ import annotations

from datetime import datetime, timedelta
from unittest import TestCase

from jarvis_ai.agents.health import (
    AgentHealthRecord,
    DegradationEvent,
    HealthMetrics,
    HealthStatus,
)


class TestHealthStatus(TestCase):
    """Tests for HealthStatus enum."""

    def test_health_status_values(self) -> None:
        """Verify HealthStatus has all required values."""
        self.assertEqual(HealthStatus.HEALTHY.value, "healthy")
        self.assertEqual(HealthStatus.DEGRADED.value, "degraded")
        self.assertEqual(HealthStatus.UNHEALTHY.value, "unhealthy")
        self.assertEqual(HealthStatus.UNKNOWN.value, "unknown")

    def test_health_status_count(self) -> None:
        """Verify HealthStatus has exactly 4 values."""
        self.assertEqual(len(HealthStatus), 4)


class TestHealthMetrics(TestCase):
    """Tests for HealthMetrics dataclass."""

    def test_health_metrics_defaults(self) -> None:
        """Verify HealthMetrics default values."""
        metrics = HealthMetrics(agent_id="test_agent")
        self.assertEqual(metrics.agent_id, "test_agent")
        self.assertEqual(metrics.response_time_ms, 0.0)
        self.assertEqual(metrics.error_rate, 0.0)
        self.assertEqual(metrics.memory_usage_mb, 0.0)
        self.assertEqual(metrics.task_success_rate, 1.0)
        self.assertIsInstance(metrics.last_heartbeat, datetime)
        self.assertIsInstance(metrics.collected_at, datetime)

    def test_health_metrics_custom_values(self) -> None:
        """Verify HealthMetrics with custom values."""
        now = datetime.now()
        metrics = HealthMetrics(
            agent_id="custom_agent",
            response_time_ms=150.5,
            error_rate=0.05,
            memory_usage_mb=256.0,
            task_success_rate=0.95,
            last_heartbeat=now,
            collected_at=now,
        )
        self.assertEqual(metrics.agent_id, "custom_agent")
        self.assertEqual(metrics.response_time_ms, 150.5)
        self.assertEqual(metrics.error_rate, 0.05)
        self.assertEqual(metrics.memory_usage_mb, 256.0)
        self.assertEqual(metrics.task_success_rate, 0.95)
        self.assertEqual(metrics.last_heartbeat, now)
        self.assertEqual(metrics.collected_at, now)

    def test_health_metrics_to_dict(self) -> None:
        """Verify HealthMetrics.to_dict() serialization."""
        metrics = HealthMetrics(
            agent_id="serialize_agent",
            response_time_ms=100.0,
            error_rate=0.1,
            memory_usage_mb=128.0,
            task_success_rate=0.9,
        )
        data = metrics.to_dict()
        self.assertEqual(data["agent_id"], "serialize_agent")
        self.assertEqual(data["response_time_ms"], 100.0)
        self.assertEqual(data["error_rate"], 0.1)
        self.assertEqual(data["memory_usage_mb"], 128.0)
        self.assertEqual(data["task_success_rate"], 0.9)
        self.assertIn("last_heartbeat", data)
        self.assertIn("collected_at", data)

    def test_health_metrics_from_dict(self) -> None:
        """Verify HealthMetrics.from_dict() deserialization."""
        now = datetime.now()
        data = {
            "agent_id": "deserialize_agent",
            "response_time_ms": 200.0,
            "error_rate": 0.2,
            "memory_usage_mb": 512.0,
            "task_success_rate": 0.8,
            "last_heartbeat": now.isoformat(),
            "collected_at": now.isoformat(),
        }
        metrics = HealthMetrics.from_dict(data)
        self.assertEqual(metrics.agent_id, "deserialize_agent")
        self.assertEqual(metrics.response_time_ms, 200.0)
        self.assertEqual(metrics.error_rate, 0.2)
        self.assertEqual(metrics.memory_usage_mb, 512.0)
        self.assertEqual(metrics.task_success_rate, 0.8)

    def test_health_metrics_round_trip(self) -> None:
        """Verify HealthMetrics serialization round-trip."""
        original = HealthMetrics(
            agent_id="round_trip_agent",
            response_time_ms=300.0,
            error_rate=0.15,
            memory_usage_mb=64.0,
            task_success_rate=0.85,
        )
        data = original.to_dict()
        restored = HealthMetrics.from_dict(data)
        self.assertEqual(restored.agent_id, original.agent_id)
        self.assertEqual(restored.response_time_ms, original.response_time_ms)
        self.assertEqual(restored.error_rate, original.error_rate)
        self.assertEqual(restored.memory_usage_mb, original.memory_usage_mb)
        self.assertEqual(restored.task_success_rate, original.task_success_rate)


class TestDegradationEvent(TestCase):
    """Tests for DegradationEvent dataclass."""

    def test_degradation_event_defaults(self) -> None:
        """Verify DegradationEvent default values."""
        event = DegradationEvent()
        self.assertIsInstance(event.timestamp, datetime)
        self.assertEqual(event.previous_status, HealthStatus.HEALTHY)
        self.assertEqual(event.reason, "")
        self.assertIsNone(event.metrics_snapshot)

    def test_degradation_event_custom_values(self) -> None:
        """Verify DegradationEvent with custom values."""
        metrics = HealthMetrics(agent_id="test_agent")
        event = DegradationEvent(
            previous_status=HealthStatus.HEALTHY,
            reason="High error rate detected",
            metrics_snapshot=metrics,
        )
        self.assertEqual(event.previous_status, HealthStatus.HEALTHY)
        self.assertEqual(event.reason, "High error rate detected")
        self.assertEqual(event.metrics_snapshot.agent_id, "test_agent")

    def test_degradation_event_to_dict(self) -> None:
        """Verify DegradationEvent.to_dict() serialization."""
        metrics = HealthMetrics(agent_id="event_agent", response_time_ms=500.0)
        event = DegradationEvent(
            previous_status=HealthStatus.HEALTHY,
            reason="Memory threshold exceeded",
            metrics_snapshot=metrics,
        )
        data = event.to_dict()
        self.assertEqual(data["previous_status"], "healthy")
        self.assertEqual(data["reason"], "Memory threshold exceeded")
        self.assertIsNotNone(data["metrics_snapshot"])
        self.assertEqual(data["metrics_snapshot"]["agent_id"], "event_agent")

    def test_degradation_event_to_dict_no_metrics(self) -> None:
        """Verify DegradationEvent.to_dict() without metrics."""
        event = DegradationEvent(reason="No metrics available")
        data = event.to_dict()
        self.assertIsNone(data["metrics_snapshot"])

    def test_degradation_event_from_dict(self) -> None:
        """Verify DegradationEvent.from_dict() deserialization."""
        data = {
            "timestamp": datetime.now().isoformat(),
            "previous_status": "healthy",
            "reason": "Test degradation",
            "metrics_snapshot": {
                "agent_id": "restore_agent",
                "response_time_ms": 100.0,
                "error_rate": 0.5,
                "memory_usage_mb": 128.0,
                "task_success_rate": 0.5,
            },
        }
        event = DegradationEvent.from_dict(data)
        self.assertEqual(event.previous_status, HealthStatus.HEALTHY)
        self.assertEqual(event.reason, "Test degradation")
        self.assertEqual(event.metrics_snapshot.agent_id, "restore_agent")


class TestAgentHealthRecord(TestCase):
    """Tests for AgentHealthRecord dataclass."""

    def test_agent_health_record_defaults(self) -> None:
        """Verify AgentHealthRecord default values."""
        record = AgentHealthRecord(agent_id="test_agent")
        self.assertEqual(record.agent_id, "test_agent")
        self.assertEqual(record.status, HealthStatus.UNKNOWN)
        self.assertIsNone(record.metrics)
        self.assertEqual(record.consecutive_failures, 0)
        self.assertIsNone(record.last_check_time)
        self.assertEqual(record.recovery_attempts, 0)
        self.assertEqual(record.degradation_history, [])
        self.assertIsNone(record.last_degraded_at)
        self.assertFalse(record.task_assignment_blocked)

    def test_agent_health_record_custom_values(self) -> None:
        """Verify AgentHealthRecord with custom values."""
        metrics = HealthMetrics(agent_id="custom_agent")
        now = datetime.now()
        record = AgentHealthRecord(
            agent_id="custom_agent",
            status=HealthStatus.DEGRADED,
            metrics=metrics,
            consecutive_failures=3,
            last_check_time=now,
            recovery_attempts=2,
            degradation_history=[DegradationEvent(reason="Test")],
            last_degraded_at=now,
            task_assignment_blocked=True,
        )
        self.assertEqual(record.status, HealthStatus.DEGRADED)
        self.assertEqual(record.metrics.agent_id, "custom_agent")
        self.assertEqual(record.consecutive_failures, 3)
        self.assertEqual(record.recovery_attempts, 2)
        self.assertEqual(len(record.degradation_history), 1)
        self.assertTrue(record.task_assignment_blocked)

    def test_agent_health_record_invalid_consecutive_failures(self) -> None:
        """Verify negative consecutive_failures raises ValueError."""
        with self.assertRaises(ValueError):
            AgentHealthRecord(agent_id="invalid_agent", consecutive_failures=-1)

    def test_agent_health_record_invalid_recovery_attempts(self) -> None:
        """Verify negative recovery_attempts raises ValueError."""
        with self.assertRaises(ValueError):
            AgentHealthRecord(agent_id="invalid_agent", recovery_attempts=-1)

    def test_record_failure(self) -> None:
        """Verify record_failure increments counter."""
        record = AgentHealthRecord(agent_id="failure_agent")
        self.assertEqual(record.consecutive_failures, 0)
        record.record_failure()
        self.assertEqual(record.consecutive_failures, 1)
        record.record_failure()
        self.assertEqual(record.consecutive_failures, 2)
        self.assertIsNotNone(record.last_check_time)

    def test_record_success(self) -> None:
        """Verify record_success resets counter."""
        record = AgentHealthRecord(
            agent_id="success_agent",
            consecutive_failures=5
        )
        self.assertEqual(record.consecutive_failures, 5)
        record.record_success()
        self.assertEqual(record.consecutive_failures, 0)
        self.assertIsNotNone(record.last_check_time)

    def test_record_degradation(self) -> None:
        """Verify record_degradation adds event and updates fields."""
        record = AgentHealthRecord(agent_id="degrade_agent")
        metrics = HealthMetrics(agent_id="degrade_agent", response_time_ms=500.0)
        
        record.record_degradation("High error rate", metrics)
        
        self.assertEqual(record.status, HealthStatus.DEGRADED)
        self.assertEqual(len(record.degradation_history), 1)
        self.assertIsNotNone(record.last_degraded_at)
        self.assertEqual(record.degradation_history[0].reason, "High error rate")

    def test_record_recovery_attempt(self) -> None:
        """Verify record_recovery_attempt increments counter."""
        record = AgentHealthRecord(agent_id="recovery_agent")
        self.assertEqual(record.recovery_attempts, 0)
        record.record_recovery_attempt()
        self.assertEqual(record.recovery_attempts, 1)
        record.record_recovery_attempt()
        self.assertEqual(record.recovery_attempts, 2)

    def test_reset_recovery_attempts(self) -> None:
        """Verify reset_recovery_attempts resets counter."""
        record = AgentHealthRecord(
            agent_id="reset_agent",
            recovery_attempts=5
        )
        self.assertEqual(record.recovery_attempts, 5)
        record.reset_recovery_attempts()
        self.assertEqual(record.recovery_attempts, 0)

    def test_block_unblock_tasks(self) -> None:
        """Verify block_tasks and unblock_tasks methods."""
        record = AgentHealthRecord(agent_id="block_agent")
        self.assertFalse(record.task_assignment_blocked)
        record.block_tasks()
        self.assertTrue(record.task_assignment_blocked)
        record.unblock_tasks()
        self.assertFalse(record.task_assignment_blocked)

    def test_update_status(self) -> None:
        """Verify update_status changes status."""
        record = AgentHealthRecord(agent_id="status_agent")
        self.assertEqual(record.status, HealthStatus.UNKNOWN)
        record.update_status(HealthStatus.HEALTHY)
        self.assertEqual(record.status, HealthStatus.HEALTHY)
        self.assertIsNotNone(record.last_check_time)

    def test_update_metrics(self) -> None:
        """Verify update_metrics updates metrics."""
        record = AgentHealthRecord(agent_id="metrics_agent")
        self.assertIsNone(record.metrics)
        metrics = HealthMetrics(agent_id="metrics_agent", response_time_ms=200.0)
        record.update_metrics(metrics)
        self.assertEqual(record.metrics.agent_id, "metrics_agent")
        self.assertIsNotNone(record.last_check_time)

    def test_get_degradation_count(self) -> None:
        """Verify get_degradation_count returns correct count."""
        record = AgentHealthRecord(agent_id="count_agent")
        self.assertEqual(record.get_degradation_count(), 0)
        record.record_degradation("Reason 1")
        record.record_degradation("Reason 2")
        self.assertEqual(record.get_degradation_count(), 2)

    def test_is_healthy_degraded_unhealthy(self) -> None:
        """Verify status check methods."""
        record = AgentHealthRecord(agent_id="check_agent")
        
        record.status = HealthStatus.HEALTHY
        self.assertTrue(record.is_healthy())
        self.assertFalse(record.is_degraded())
        self.assertFalse(record.is_unhealthy())
        
        record.status = HealthStatus.DEGRADED
        self.assertFalse(record.is_healthy())
        self.assertTrue(record.is_degraded())
        self.assertFalse(record.is_unhealthy())
        
        record.status = HealthStatus.UNHEALTHY
        self.assertFalse(record.is_healthy())
        self.assertFalse(record.is_degraded())
        self.assertTrue(record.is_unhealthy())

    def test_to_dict(self) -> None:
        """Verify to_dict serialization."""
        now = datetime.now()
        record = AgentHealthRecord(
            agent_id="serialize_agent",
            status=HealthStatus.DEGRADED,
            metrics=HealthMetrics(agent_id="serialize_agent"),
            consecutive_failures=2,
            last_check_time=now,
            recovery_attempts=1,
            degradation_history=[DegradationEvent(reason="Test")],
            last_degraded_at=now,
            task_assignment_blocked=True,
        )
        data = record.to_dict()
        self.assertEqual(data["agent_id"], "serialize_agent")
        self.assertEqual(data["status"], "degraded")
        self.assertEqual(data["consecutive_failures"], 2)
        self.assertEqual(data["recovery_attempts"], 1)
        self.assertEqual(len(data["degradation_history"]), 1)
        self.assertTrue(data["task_assignment_blocked"])

    def test_to_dict_no_metrics(self) -> None:
        """Verify to_dict serialization without metrics."""
        record = AgentHealthRecord(agent_id="no_metrics_agent")
        data = record.to_dict()
        self.assertIsNone(data["metrics"])

    def test_from_dict(self) -> None:
        """Verify from_dict deserialization."""
        now = datetime.now()
        data = {
            "agent_id": "restore_agent",
            "status": "unhealthy",
            "metrics": {
                "agent_id": "restore_agent",
                "response_time_ms": 100.0,
                "error_rate": 0.1,
                "memory_usage_mb": 64.0,
                "task_success_rate": 0.9,
            },
            "consecutive_failures": 3,
            "last_check_time": now.isoformat(),
            "recovery_attempts": 2,
            "degradation_history": [
                {
                    "timestamp": now.isoformat(),
                    "previous_status": "healthy",
                    "reason": "Test event",
                    "metrics_snapshot": None,
                }
            ],
            "last_degraded_at": now.isoformat(),
            "task_assignment_blocked": True,
        }
        record = AgentHealthRecord.from_dict(data)
        self.assertEqual(record.agent_id, "restore_agent")
        self.assertEqual(record.status, HealthStatus.UNHEALTHY)
        self.assertEqual(record.consecutive_failures, 3)
        self.assertEqual(record.recovery_attempts, 2)
        self.assertEqual(len(record.degradation_history), 1)
        self.assertTrue(record.task_assignment_blocked)

    def test_round_trip(self) -> None:
        """Verify serialization round-trip."""
        original = AgentHealthRecord(
            agent_id="round_trip_agent",
            status=HealthStatus.HEALTHY,
            metrics=HealthMetrics(
                agent_id="round_trip_agent",
                response_time_ms=150.0,
                error_rate=0.05,
                memory_usage_mb=128.0,
                task_success_rate=0.95,
            ),
            consecutive_failures=1,
            recovery_attempts=1,
            degradation_history=[DegradationEvent(reason="First degradation")],
            task_assignment_blocked=False,
        )
        data = original.to_dict()
        restored = AgentHealthRecord.from_dict(data)
        
        self.assertEqual(restored.agent_id, original.agent_id)
        self.assertEqual(restored.status, original.status)
        self.assertEqual(restored.consecutive_failures, original.consecutive_failures)
        self.assertEqual(restored.recovery_attempts, original.recovery_attempts)
        self.assertEqual(len(restored.degradation_history), len(original.degradation_history))
        self.assertEqual(
            restored.degradation_history[0].reason, 
            original.degradation_history[0].reason
        )
        self.assertEqual(restored.task_assignment_blocked, original.task_assignment_blocked)


class TestHealthStatusTransitions(TestCase):
    """Tests for realistic health status transition scenarios."""

    def test_healthy_to_degraded_transition(self) -> None:
        """Test transition from HEALTHY to DEGRADED status."""
        record = AgentHealthRecord(
            agent_id="transition_agent",
            status=HealthStatus.HEALTHY,
        )
        
        # Simulate failures leading to degradation
        record.record_failure()
        record.record_failure()
        record.record_failure()
        
        # Mark as degraded
        metrics = HealthMetrics(
            agent_id="transition_agent",
            error_rate=0.3,
            task_success_rate=0.7,
        )
        record.record_degradation("Error rate exceeded threshold", metrics)
        
        self.assertEqual(record.status, HealthStatus.DEGRADED)
        self.assertEqual(record.consecutive_failures, 3)
        self.assertEqual(len(record.degradation_history), 1)

    def test_degraded_to_healthy_transition(self) -> None:
        """Test transition from DEGRADED back to HEALTHY status."""
        record = AgentHealthRecord(
            agent_id="recovery_agent",
            status=HealthStatus.DEGRADED,
            consecutive_failures=3,
            recovery_attempts=2,
        )
        record.block_tasks()
        
        # Simulate recovery
        record.record_success()
        record.reset_recovery_attempts()
        record.unblock_tasks()
        record.update_status(HealthStatus.HEALTHY)
        
        self.assertEqual(record.status, HealthStatus.HEALTHY)
        self.assertEqual(record.consecutive_failures, 0)
        self.assertEqual(record.recovery_attempts, 0)
        self.assertFalse(record.task_assignment_blocked)

    def test_multiple_degradations_tracking(self) -> None:
        """Test tracking multiple degradation events over time."""
        record = AgentHealthRecord(
            agent_id="multi_degrade_agent",
            status=HealthStatus.HEALTHY,
        )
        
        # First degradation
        record.record_degradation("High memory usage")
        self.assertEqual(record.get_degradation_count(), 1)
        
        # Recovery
        record.update_status(HealthStatus.HEALTHY)
        
        # Second degradation
        record.record_degradation("Slow response time")
        self.assertEqual(record.get_degradation_count(), 2)
        
        # Verify both events are tracked
        reasons = [e.reason for e in record.degradation_history]
        self.assertIn("High memory usage", reasons)
        self.assertIn("Slow response time", reasons)
