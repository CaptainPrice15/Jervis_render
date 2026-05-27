"""Tests for hierarchical agent team management.

This module tests the TeamRole enum and related hierarchy components.
"""
import pytest
from jarvis_ai.agents.hierarchy import TeamRole


class TestTeamRole:
    """Tests for TeamRole enum."""

    def test_team_role_values(self) -> None:
        """Test that TeamRole has the correct values."""
        assert TeamRole.MANAGER.value == "manager"
        assert TeamRole.WORKER.value == "worker"
        assert TeamRole.REVIEWER.value == "reviewer"

    def test_team_role_count(self) -> None:
        """Test that TeamRole has exactly three values."""
        assert len(TeamRole) == 3

    def test_team_role_from_string(self) -> None:
        """Test creating TeamRole from string value."""
        assert TeamRole("manager") == TeamRole.MANAGER
        assert TeamRole("worker") == TeamRole.WORKER
        assert TeamRole("reviewer") == TeamRole.REVIEWER

    def test_is_managerial_for_manager(self) -> None:
        """Test that MANAGER role is managerial."""
        assert TeamRole.MANAGER.is_managerial() is True

    def test_is_managerial_for_worker(self) -> None:
        """Test that WORKER role is not managerial."""
        assert TeamRole.WORKER.is_managerial() is False

    def test_is_managerial_for_reviewer(self) -> None:
        """Test that REVIEWER role is not managerial."""
        assert TeamRole.REVIEWER.is_managerial() is False

    def test_can_review_for_reviewer(self) -> None:
        """Test that REVIEWER role can review."""
        assert TeamRole.REVIEWER.can_review() is True

    def test_can_review_for_manager(self) -> None:
        """Test that MANAGER role can review."""
        assert TeamRole.MANAGER.can_review() is True

    def test_can_review_for_worker(self) -> None:
        """Test that WORKER role cannot review."""
        assert TeamRole.WORKER.can_review() is False

    def test_team_role_string_representation(self) -> None:
        """Test string representation of TeamRole."""
        assert str(TeamRole.MANAGER) == "TeamRole.MANAGER"
        assert str(TeamRole.WORKER) == "TeamRole.WORKER"
        assert str(TeamRole.REVIEWER) == "TeamRole.REVIEWER"
