"""Tests for agent lifecycle tracking module.

Unit tests for SpawnEvent dataclass and SpawnEventType enum.
"""
import pytest
from datetime import datetime
from jarvis_ai.agents.lifecycle import SpawnEvent, SpawnEventType


class TestSpawnEventType:
    """Tests for SpawnEventType enum."""

    def test_spawned_value(self):
        """SPAWNED event type has correct value."""
        assert SpawnEventType.SPAWNED.value == "spawned"

    def test_terminated_value(self):
        """TERMINATED event type has correct value."""
        assert SpawnEventType.TERMINATED.value == "terminated"

    def test_failed_value(self):
        """FAILED event type has correct value."""
        assert SpawnEventType.FAILED.value == "failed"

    def test_recovered_value(self):
        """RECOVERED event type has correct value."""
        assert SpawnEventType.RECOVERED.value == "recovered"

    def test_idle_timeout_value(self):
        """IDLE_TIMEOUT event type has correct value."""
        assert SpawnEventType.IDLE_TIMEOUT.value == "idle_timeout"

    def test_all_event_types_exist(self):
        """All expected event types are defined."""
        expected_types = {"spawned", "terminated", "failed", "recovered", "idle_timeout"}
        actual_types = {e.value for e in SpawnEventType}
        assert actual_types == expected_types


class TestSpawnEventCreation:
    """Tests for SpawnEvent dataclass creation."""

    def test_create_minimal_event(self):
        """Create event with only required fields."""
        event = SpawnEvent(
            agent_id="agent_001",
            agent_type="research_agent",
            event_type="spawned",
        )
        
        assert event.agent_id == "agent_001"
        assert event.agent_type == "research_agent"
        assert event.event_type == "spawned"
        assert event.reason == ""
        assert event.parent_agent_id is None
        assert event.event_id is not None
        assert isinstance(event.timestamp, datetime)

    def test_create_full_event(self):
        """Create event with all fields."""
        timestamp = datetime(2024, 1, 15, 10, 30, 0)
        event = SpawnEvent(
            event_id="event_12345",
            agent_id="agent_002",
            agent_type="coding_agent",
            event_type="terminated",
            timestamp=timestamp,
            reason="Idle timeout after 5 minutes",
            parent_agent_id="supervisor_agent",
        )
        
        assert event.event_id == "event_12345"
        assert event.agent_id == "agent_002"
        assert event.agent_type == "coding_agent"
        assert event.event_type == "terminated"
        assert event.timestamp == timestamp
        assert event.reason == "Idle timeout after 5 minutes"
        assert event.parent_agent_id == "supervisor_agent"

    def test_auto_generated_event_id(self):
        """Event ID is auto-generated if not provided."""
        event1 = SpawnEvent(
            agent_id="agent_001",
            agent_type="research_agent",
            event_type="spawned",
        )
        event2 = SpawnEvent(
            agent_id="agent_002",
            agent_type="research_agent",
            event_type="spawned",
        )
        
        assert event1.event_id != event2.event_id
        assert len(event1.event_id) == 12
        assert len(event2.event_id) == 12

    def test_auto_generated_timestamp(self):
        """Timestamp is auto-generated if not provided."""
        before = datetime.now()
        event = SpawnEvent(
            agent_id="agent_001",
            agent_type="research_agent",
            event_type="spawned",
        )
        after = datetime.now()
        
        assert before <= event.timestamp <= after

    def test_create_with_enum_event_type(self):
        """Create event using SpawnEventType enum."""
        event = SpawnEvent(
            agent_id="agent_001",
            agent_type="research_agent",
            event_type=SpawnEventType.SPAWNED.value,
        )
        
        assert event.event_type == "spawned"


class TestSpawnEventValidation:
    """Tests for SpawnEvent validation."""

    def test_empty_agent_id_raises_error(self):
        """Empty agent_id raises ValueError."""
        with pytest.raises(ValueError, match="agent_id cannot be empty"):
            SpawnEvent(
                agent_id="",
                agent_type="research_agent",
                event_type="spawned",
            )

    def test_empty_agent_type_raises_error(self):
        """Empty agent_type raises ValueError."""
        with pytest.raises(ValueError, match="agent_type cannot be empty"):
            SpawnEvent(
                agent_id="agent_001",
                agent_type="",
                event_type="spawned",
            )

    def test_empty_event_type_raises_error(self):
        """Empty event_type raises ValueError."""
        with pytest.raises(ValueError, match="event_type cannot be empty"):
            SpawnEvent(
                agent_id="agent_001",
                agent_type="research_agent",
                event_type="",
            )

    def test_invalid_event_type_raises_error(self):
        """Invalid event_type raises ValueError."""
        with pytest.raises(ValueError, match="event_type must be one of"):
            SpawnEvent(
                agent_id="agent_001",
                agent_type="research_agent",
                event_type="invalid_type",
            )


class TestSpawnEventSerialization:
    """Tests for SpawnEvent serialization methods."""

    def test_to_dict(self):
        """Convert event to dictionary."""
        timestamp = datetime(2024, 1, 15, 10, 30, 0)
        event = SpawnEvent(
            event_id="event_12345",
            agent_id="agent_001",
            agent_type="research_agent",
            event_type="spawned",
            timestamp=timestamp,
            reason="Workload increase",
            parent_agent_id="supervisor_agent",
        )
        
        result = event.to_dict()
        
        assert result == {
            "event_id": "event_12345",
            "agent_id": "agent_001",
            "agent_type": "research_agent",
            "event_type": "spawned",
            "timestamp": "2024-01-15T10:30:00",
            "reason": "Workload increase",
            "parent_agent_id": "supervisor_agent",
        }

    def test_to_dict_with_none_parent(self):
        """Convert event to dictionary with None parent_agent_id."""
        event = SpawnEvent(
            agent_id="agent_001",
            agent_type="research_agent",
            event_type="spawned",
        )
        
        result = event.to_dict()
        
        assert result["parent_agent_id"] is None

    def test_from_dict_minimal(self):
        """Create event from minimal dictionary."""
        data = {
            "agent_id": "agent_001",
            "agent_type": "research_agent",
            "event_type": "spawned",
        }
        
        event = SpawnEvent.from_dict(data)
        
        assert event.agent_id == "agent_001"
        assert event.agent_type == "research_agent"
        assert event.event_type == "spawned"
        assert event.reason == ""
        assert event.parent_agent_id is None

    def test_from_dict_full(self):
        """Create event from full dictionary."""
        data = {
            "event_id": "event_12345",
            "agent_id": "agent_001",
            "agent_type": "research_agent",
            "event_type": "spawned",
            "timestamp": "2024-01-15T10:30:00",
            "reason": "Workload increase",
            "parent_agent_id": "supervisor_agent",
        }
        
        event = SpawnEvent.from_dict(data)
        
        assert event.event_id == "event_12345"
        assert event.agent_id == "agent_001"
        assert event.agent_type == "research_agent"
        assert event.event_type == "spawned"
        assert event.timestamp == datetime(2024, 1, 15, 10, 30, 0)
        assert event.reason == "Workload increase"
        assert event.parent_agent_id == "supervisor_agent"

    def test_roundtrip_serialization(self):
        """Event survives to_dict/from_dict roundtrip."""
        original = SpawnEvent(
            event_id="event_12345",
            agent_id="agent_001",
            agent_type="research_agent",
            event_type="spawned",
            timestamp=datetime(2024, 1, 15, 10, 30, 0),
            reason="Workload increase",
            parent_agent_id="supervisor_agent",
        )
        
        data = original.to_dict()
        restored = SpawnEvent.from_dict(data)
        
        assert restored.event_id == original.event_id
        assert restored.agent_id == original.agent_id
        assert restored.agent_type == original.agent_type
        assert restored.event_type == original.event_type
        assert restored.timestamp == original.timestamp
        assert restored.reason == original.reason
        assert restored.parent_agent_id == original.parent_agent_id

    def test_from_dict_missing_required_raises_error(self):
        """from_dict raises KeyError for missing required fields."""
        data = {"agent_id": "agent_001"}  # Missing agent_type and event_type
        
        with pytest.raises(KeyError):
            SpawnEvent.from_dict(data)
