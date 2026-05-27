"""Tests for agent auto-recovery system components.

This module contains unit tests for the RecoveryPolicy dataclass and related
components in the recovery module.
"""
from datetime import timedelta

import pytest

from jarvis_ai.agents.recovery import BackoffStrategy, RecoveryPolicy, RecoveryState, RecoveryStrategy


class TestRecoveryState:
    """Tests for RecoveryState enum."""

    def test_idle_value(self) -> None:
        """IDLE state has correct value."""
        assert RecoveryState.IDLE.value == "idle"

    def test_recovering_value(self) -> None:
        """RECOVERING state has correct value."""
        assert RecoveryState.RECOVERING.value == "recovering"

    def test_recovered_value(self) -> None:
        """RECOVERED state has correct value."""
        assert RecoveryState.RECOVERED.value == "recovered"

    def test_quarantined_value(self) -> None:
        """QUARANTINED state has correct value."""
        assert RecoveryState.QUARANTINED.value == "quarantined"

    def test_all_states_exist(self) -> None:
        """All expected states are defined."""
        expected_states = {"idle", "recovering", "recovered", "quarantined"}
        actual_states = {state.value for state in RecoveryState}
        assert actual_states == expected_states


class TestRecoveryStrategy:
    """Tests for RecoveryStrategy enum."""

    def test_restart_value(self) -> None:
        """RESTART strategy has correct value."""
        assert RecoveryStrategy.RESTART.value == "restart"

    def test_reassign_value(self) -> None:
        """REASSIGN strategy has correct value."""
        assert RecoveryStrategy.REASSIGN.value == "reassign"

    def test_restore_state_value(self) -> None:
        """RESTORE_STATE strategy has correct value."""
        assert RecoveryStrategy.RESTORE_STATE.value == "restore_state"

    def test_failover_value(self) -> None:
        """FAILOVER strategy has correct value."""
        assert RecoveryStrategy.FAILOVER.value == "failover"

    def test_graceful_degradation_value(self) -> None:
        """GRACEFUL_DEGRADATION strategy has correct value."""
        assert RecoveryStrategy.GRACEFUL_DEGRADATION.value == "graceful_degradation"


class TestBackoffStrategy:
    """Tests for BackoffStrategy enum."""

    def test_fixed_value(self) -> None:
        """FIXED strategy has correct value."""
        assert BackoffStrategy.FIXED.value == "fixed"

    def test_linear_value(self) -> None:
        """LINEAR strategy has correct value."""
        assert BackoffStrategy.LINEAR.value == "linear"

    def test_exponential_value(self) -> None:
        """EXPONENTIAL strategy has correct value."""
        assert BackoffStrategy.EXPONENTIAL.value == "exponential"

    def test_exponential_with_jitter_value(self) -> None:
        """EXPONENTIAL_WITH_JITTER strategy has correct value."""
        assert BackoffStrategy.EXPONENTIAL_WITH_JITTER.value == "exponential_with_jitter"

    def test_all_strategies_exist(self) -> None:
        """All expected strategies are defined."""
        expected_strategies = {"fixed", "linear", "exponential", "exponential_with_jitter"}
        actual_strategies = {strategy.value for strategy in BackoffStrategy}
        assert actual_strategies == expected_strategies


class TestRecoveryPolicyCreation:
    """Tests for RecoveryPolicy dataclass creation."""

    def test_create_with_defaults(self) -> None:
        """Create policy with all default values."""
        policy = RecoveryPolicy()
        
        assert policy.max_attempts == 3
        assert policy.backoff_strategy == BackoffStrategy.EXPONENTIAL
        assert policy.base_delay == timedelta(seconds=1)
        assert policy.max_delay == timedelta(minutes=5)
        assert policy.exponential_base == 2.0
        assert policy.timeout_seconds == 60.0
        assert policy.quarantine_threshold == 3
        assert policy.alert_after_attempts == 2
        assert policy.recovery_actions == []
        assert len(policy.strategies) == 3

    def test_create_with_custom_values(self) -> None:
        """Create policy with custom values."""
        policy = RecoveryPolicy(
            max_attempts=5,
            backoff_strategy=BackoffStrategy.LINEAR,
            base_delay=timedelta(seconds=2),
            max_delay=timedelta(minutes=10),
            exponential_base=3.0,
            timeout_seconds=120.0,
            quarantine_threshold=4,
            alert_after_attempts=3,
        )
        
        assert policy.max_attempts == 5
        assert policy.backoff_strategy == BackoffStrategy.LINEAR
        assert policy.base_delay == timedelta(seconds=2)
        assert policy.max_delay == timedelta(minutes=10)
        assert policy.exponential_base == 3.0
        assert policy.timeout_seconds == 120.0
        assert policy.quarantine_threshold == 4
        assert policy.alert_after_attempts == 3

    def test_create_with_recovery_actions(self) -> None:
        """Create policy with recovery action callbacks."""
        action1 = lambda agent_id: f"action1_{agent_id}"
        action2 = lambda agent_id: f"action2_{agent_id}"
        
        policy = RecoveryPolicy(recovery_actions=[action1, action2])
        
        assert len(policy.recovery_actions) == 2
        assert policy.recovery_actions[0]("agent1") == "action1_agent1"
        assert policy.recovery_actions[1]("agent2") == "action2_agent2"

    def test_create_with_custom_strategies(self) -> None:
        """Create policy with custom recovery strategies."""
        policy = RecoveryPolicy(
            strategies=[
                RecoveryStrategy.FAILOVER.value,
                RecoveryStrategy.GRACEFUL_DEGRADATION.value,
            ]
        )
        
        assert len(policy.strategies) == 2
        assert policy.strategies[0] == "failover"
        assert policy.strategies[1] == "graceful_degradation"


class TestRecoveryPolicyValidation:
    """Tests for RecoveryPolicy validation."""

    def test_max_attempts_zero_raises_error(self) -> None:
        """max_attempts of zero raises ValueError."""
        with pytest.raises(ValueError, match="max_attempts must be at least 1"):
            RecoveryPolicy(max_attempts=0)

    def test_max_attempts_negative_raises_error(self) -> None:
        """Negative max_attempts raises ValueError."""
        with pytest.raises(ValueError, match="max_attempts must be at least 1"):
            RecoveryPolicy(max_attempts=-1)

    def test_exponential_base_less_than_one_raises_error(self) -> None:
        """exponential_base less than 1.0 raises ValueError."""
        with pytest.raises(ValueError, match="exponential_base must be at least 1.0"):
            RecoveryPolicy(exponential_base=0.5)

    def test_timeout_seconds_zero_raises_error(self) -> None:
        """timeout_seconds of zero raises ValueError."""
        with pytest.raises(ValueError, match="timeout_seconds must be positive"):
            RecoveryPolicy(timeout_seconds=0)

    def test_timeout_seconds_negative_raises_error(self) -> None:
        """Negative timeout_seconds raises ValueError."""
        with pytest.raises(ValueError, match="timeout_seconds must be positive"):
            RecoveryPolicy(timeout_seconds=-30)

    def test_quarantine_threshold_zero_raises_error(self) -> None:
        """quarantine_threshold of zero raises ValueError."""
        with pytest.raises(ValueError, match="quarantine_threshold must be at least 1"):
            RecoveryPolicy(quarantine_threshold=0)

    def test_quarantine_threshold_negative_raises_error(self) -> None:
        """Negative quarantine_threshold raises ValueError."""
        with pytest.raises(ValueError, match="quarantine_threshold must be at least 1"):
            RecoveryPolicy(quarantine_threshold=-1)

    def test_alert_after_attempts_zero_raises_error(self) -> None:
        """alert_after_attempts of zero raises ValueError."""
        with pytest.raises(ValueError, match="alert_after_attempts must be at least 1"):
            RecoveryPolicy(alert_after_attempts=0)


class TestRecoveryPolicyCalculateBackoff:
    """Tests for RecoveryPolicy.calculate_backoff method."""

    def test_fixed_backoff(self) -> None:
        """Fixed backoff returns same delay for all attempts."""
        policy = RecoveryPolicy(
            backoff_strategy=BackoffStrategy.FIXED,
            base_delay=timedelta(seconds=5),
        )
        
        for attempt in range(1, 5):
            assert policy.calculate_backoff(attempt) == timedelta(seconds=5)

    def test_linear_backoff(self) -> None:
        """Linear backoff increases linearly with attempt number."""
        policy = RecoveryPolicy(
            backoff_strategy=BackoffStrategy.LINEAR,
            base_delay=timedelta(seconds=2),
        )
        
        assert policy.calculate_backoff(1) == timedelta(seconds=2)
        assert policy.calculate_backoff(2) == timedelta(seconds=4)
        assert policy.calculate_backoff(3) == timedelta(seconds=6)
        assert policy.calculate_backoff(4) == timedelta(seconds=8)

    def test_exponential_backoff(self) -> None:
        """Exponential backoff increases exponentially."""
        policy = RecoveryPolicy(
            backoff_strategy=BackoffStrategy.EXPONENTIAL,
            base_delay=timedelta(seconds=1),
            exponential_base=2.0,
        )
        
        assert policy.calculate_backoff(1) == timedelta(seconds=1)
        assert policy.calculate_backoff(2) == timedelta(seconds=2)
        assert policy.calculate_backoff(3) == timedelta(seconds=4)
        assert policy.calculate_backoff(4) == timedelta(seconds=8)

    def test_exponential_backoff_with_different_base(self) -> None:
        """Exponential backoff with custom exponential base."""
        policy = RecoveryPolicy(
            backoff_strategy=BackoffStrategy.EXPONENTIAL,
            base_delay=timedelta(seconds=1),
            exponential_base=3.0,
        )
        
        assert policy.calculate_backoff(1) == timedelta(seconds=1)
        assert policy.calculate_backoff(2) == timedelta(seconds=3)
        assert policy.calculate_backoff(3) == timedelta(seconds=9)

    def test_exponential_with_jitter_backoff(self) -> None:
        """Exponential with jitter adds randomness."""
        policy = RecoveryPolicy(
            backoff_strategy=BackoffStrategy.EXPONENTIAL_WITH_JITTER,
            base_delay=timedelta(seconds=1),
            exponential_base=2.0,
        )
        
        # Run multiple times to verify jitter is applied
        base_delay = timedelta(seconds=4)  # Expected base for attempt 3
        for _ in range(10):
            delay = policy.calculate_backoff(3)
            # Delay should be at least the base delay
            assert delay >= base_delay
            # Delay should not exceed base + half base_delay (0.5 seconds)
            assert delay <= base_delay + timedelta(seconds=0.5)

    def test_backoff_capped_at_max_delay(self) -> None:
        """Backoff is capped at max_delay."""
        policy = RecoveryPolicy(
            backoff_strategy=BackoffStrategy.EXPONENTIAL,
            base_delay=timedelta(seconds=1),
            max_delay=timedelta(seconds=10),
            exponential_base=2.0,
        )
        
        # Attempt 5 would be 16 seconds without cap
        assert policy.calculate_backoff(5) == timedelta(seconds=10)
        assert policy.calculate_backoff(6) == timedelta(seconds=10)

    def test_backoff_attempt_zero_raises_error(self) -> None:
        """Attempt number zero raises ValueError."""
        policy = RecoveryPolicy()
        
        with pytest.raises(ValueError, match="attempt_number must be at least 1"):
            policy.calculate_backoff(0)

    def test_backoff_negative_attempt_raises_error(self) -> None:
        """Negative attempt number raises ValueError."""
        policy = RecoveryPolicy()
        
        with pytest.raises(ValueError, match="attempt_number must be at least 1"):
            policy.calculate_backoff(-1)


class TestRecoveryPolicyHelperMethods:
    """Tests for RecoveryPolicy helper methods."""

    def test_should_alert(self) -> None:
        """should_alert returns True when attempt >= alert_after_attempts."""
        policy = RecoveryPolicy(alert_after_attempts=2)
        
        assert policy.should_alert(1) is False
        assert policy.should_alert(2) is True
        assert policy.should_alert(3) is True

    def test_should_quarantine(self) -> None:
        """should_quarantine returns True when attempt >= max_attempts."""
        policy = RecoveryPolicy(max_attempts=3)
        
        assert policy.should_quarantine(1) is False
        assert policy.should_quarantine(2) is False
        assert policy.should_quarantine(3) is True

    def test_get_strategy_valid(self) -> None:
        """get_strategy returns correct strategy for valid attempt numbers."""
        policy = RecoveryPolicy(
            strategies=[
                RecoveryStrategy.RESTART.value,
                RecoveryStrategy.RESTORE_STATE.value,
                RecoveryStrategy.REASSIGN.value,
            ]
        )
        
        assert policy.get_strategy(1) == "restart"
        assert policy.get_strategy(2) == "restore_state"
        assert policy.get_strategy(3) == "reassign"

    def test_get_strategy_out_of_range(self) -> None:
        """get_strategy returns None for out of range attempt numbers."""
        policy = RecoveryPolicy(max_attempts=3)
        
        assert policy.get_strategy(0) is None
        assert policy.get_strategy(4) is None
        assert policy.get_strategy(10) is None


class TestRecoveryPolicySerialization:
    """Tests for RecoveryPolicy serialization methods."""

    def test_to_dict(self) -> None:
        """Convert policy to dictionary."""
        policy = RecoveryPolicy(
            max_attempts=5,
            backoff_strategy=BackoffStrategy.LINEAR,
            base_delay=timedelta(seconds=2),
            max_delay=timedelta(minutes=10),
            exponential_base=3.0,
            timeout_seconds=120.0,
            quarantine_threshold=4,
            alert_after_attempts=3,
        )
        
        result = policy.to_dict()
        
        assert result == {
            "max_attempts": 5,
            "backoff_strategy": "linear",
            "base_delay": 2.0,
            "max_delay": 600.0,
            "exponential_base": 3.0,
            "timeout_seconds": 120.0,
            "quarantine_threshold": 4,
            "alert_after_attempts": 3,
            "strategies": ["restart", "restore_state", "reassign"],
            "recovery_actions_count": 0,
        }

    def test_to_dict_with_recovery_actions(self) -> None:
        """to_dict includes recovery_actions_count."""
        action = lambda agent_id: None
        policy = RecoveryPolicy(recovery_actions=[action, action])
        
        result = policy.to_dict()
        
        assert result["recovery_actions_count"] == 2

    def test_from_dict_minimal(self) -> None:
        """Create policy from minimal dictionary with defaults."""
        data: dict = {}
        
        policy = RecoveryPolicy.from_dict(data)
        
        assert policy.max_attempts == 3
        assert policy.backoff_strategy == BackoffStrategy.EXPONENTIAL
        assert policy.base_delay == timedelta(seconds=1)
        assert policy.max_delay == timedelta(minutes=5)
        assert policy.exponential_base == 2.0
        assert policy.timeout_seconds == 60.0
        assert policy.quarantine_threshold == 3
        assert policy.alert_after_attempts == 2
        assert policy.recovery_actions == []

    def test_from_dict_full(self) -> None:
        """Create policy from full dictionary."""
        data = {
            "max_attempts": 5,
            "backoff_strategy": "linear",
            "base_delay": 2.0,
            "max_delay": 600.0,
            "exponential_base": 3.0,
            "timeout_seconds": 120.0,
            "quarantine_threshold": 4,
            "alert_after_attempts": 3,
        }
        
        policy = RecoveryPolicy.from_dict(data)
        
        assert policy.max_attempts == 5
        assert policy.backoff_strategy == BackoffStrategy.LINEAR
        assert policy.base_delay == timedelta(seconds=2)
        assert policy.max_delay == timedelta(minutes=10)
        assert policy.exponential_base == 3.0
        assert policy.timeout_seconds == 120.0
        assert policy.quarantine_threshold == 4
        assert policy.alert_after_attempts == 3
        assert policy.recovery_actions == []

    def test_roundtrip_serialization(self) -> None:
        """Policy survives to_dict/from_dict roundtrip."""
        original = RecoveryPolicy(
            max_attempts=5,
            backoff_strategy=BackoffStrategy.LINEAR,
            base_delay=timedelta(seconds=2),
            max_delay=timedelta(minutes=10),
            exponential_base=3.0,
            timeout_seconds=120.0,
            quarantine_threshold=4,
            alert_after_attempts=3,
        )
        
        data = original.to_dict()
        restored = RecoveryPolicy.from_dict(data)
        
        assert restored.max_attempts == original.max_attempts
        assert restored.backoff_strategy == original.backoff_strategy
        assert restored.base_delay == original.base_delay
        assert restored.max_delay == original.max_delay
        assert restored.exponential_base == original.exponential_base
        assert restored.timeout_seconds == original.timeout_seconds
        assert restored.quarantine_threshold == original.quarantine_threshold
        assert restored.alert_after_attempts == original.alert_after_attempts
        # Note: recovery_actions cannot be serialized and will be empty

    def test_from_dict_with_invalid_strategy_defaults_to_exponential(self) -> None:
        """from_dict with invalid backoff_strategy defaults to exponential."""
        data = {"backoff_strategy": "invalid_strategy"}
        
        policy = RecoveryPolicy.from_dict(data)
        
        assert policy.backoff_strategy == BackoffStrategy.EXPONENTIAL
