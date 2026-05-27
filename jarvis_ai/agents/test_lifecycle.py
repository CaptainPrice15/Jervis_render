"""Unit tests for agent lifecycle management components.

Tests for AgentTemplate dataclass and related lifecycle utilities.
"""
import pytest
from datetime import datetime
from jarvis_ai.agents.lifecycle import AgentTemplate


class TestAgentTemplate:
    """Tests for the AgentTemplate dataclass."""

    def test_create_template_with_required_fields(self) -> None:
        """Test creating a template with only required fields."""
        template = AgentTemplate(
            template_id="test_agent",
            agent_class="TestAgent"
        )
        
        assert template.template_id == "test_agent"
        assert template.agent_class == "TestAgent"
        assert template.capabilities == set()
        assert template.default_config == {}
        assert template.resource_requirements == {}
        assert template.max_instances == 5
        assert isinstance(template.created_at, datetime)
        assert template.metadata == {}

    def test_create_template_with_all_fields(self) -> None:
        """Test creating a template with all fields specified."""
        template = AgentTemplate(
            template_id="research_agent_v1",
            agent_class="ResearchAgent",
            capabilities={"web_search", "document_analysis"},
            default_config={
                "system_prompt": "You are a research specialist",
                "tool_names": {"web_search", "read_file"}
            },
            resource_requirements={
                "cpu_limit": 0.5,
                "memory_mb": 512,
                "max_api_calls_per_hour": 100
            },
            max_instances=10,
            metadata={"version": "1.0", "author": "test"}
        )
        
        assert template.template_id == "research_agent_v1"
        assert template.agent_class == "ResearchAgent"
        assert template.capabilities == {"web_search", "document_analysis"}
        assert template.default_config["system_prompt"] == "You are a research specialist"
        assert template.resource_requirements["cpu_limit"] == 0.5
        assert template.max_instances == 10
        assert template.metadata["version"] == "1.0"

    def test_template_validation_empty_template_id(self) -> None:
        """Test that empty template_id raises ValueError."""
        with pytest.raises(ValueError, match="template_id cannot be empty"):
            AgentTemplate(
                template_id="",
                agent_class="TestAgent"
            )

    def test_template_validation_empty_agent_class(self) -> None:
        """Test that empty agent_class raises ValueError."""
        with pytest.raises(ValueError, match="agent_class cannot be empty"):
            AgentTemplate(
                template_id="test_agent",
                agent_class=""
            )

    def test_template_validation_invalid_max_instances(self) -> None:
        """Test that max_instances less than 1 raises ValueError."""
        with pytest.raises(ValueError, match="max_instances must be at least 1"):
            AgentTemplate(
                template_id="test_agent",
                agent_class="TestAgent",
                max_instances=0
            )
        
        with pytest.raises(ValueError, match="max_instances must be at least 1"):
            AgentTemplate(
                template_id="test_agent",
                agent_class="TestAgent",
                max_instances=-5
            )

    def test_to_dict(self) -> None:
        """Test converting template to dictionary."""
        created = datetime(2024, 1, 15, 10, 30, 0)
        template = AgentTemplate(
            template_id="test_agent",
            agent_class="TestAgent",
            capabilities={"capability_a", "capability_b"},
            default_config={"key": "value"},
            resource_requirements={"cpu": 0.5},
            max_instances=3,
            created_at=created,
            metadata={"meta": "data"}
        )
        
        result = template.to_dict()
        
        assert result["template_id"] == "test_agent"
        assert result["agent_class"] == "TestAgent"
        assert set(result["capabilities"]) == {"capability_a", "capability_b"}
        assert result["default_config"] == {"key": "value"}
        assert result["resource_requirements"] == {"cpu": 0.5}
        assert result["max_instances"] == 3
        assert result["created_at"] == "2024-01-15T10:30:00"
        assert result["metadata"] == {"meta": "data"}

    def test_from_dict(self) -> None:
        """Test creating template from dictionary."""
        data = {
            "template_id": "test_agent",
            "agent_class": "TestAgent",
            "capabilities": ["capability_a", "capability_b"],
            "default_config": {"key": "value"},
            "resource_requirements": {"cpu": 0.5},
            "max_instances": 3,
            "created_at": "2024-01-15T10:30:00",
            "metadata": {"meta": "data"}
        }
        
        template = AgentTemplate.from_dict(data)
        
        assert template.template_id == "test_agent"
        assert template.agent_class == "TestAgent"
        assert template.capabilities == {"capability_a", "capability_b"}
        assert template.default_config == {"key": "value"}
        assert template.resource_requirements == {"cpu": 0.5}
        assert template.max_instances == 3
        assert template.created_at == datetime(2024, 1, 15, 10, 30, 0)
        assert template.metadata == {"meta": "data"}

    def test_from_dict_minimal(self) -> None:
        """Test creating template from minimal dictionary."""
        data = {
            "template_id": "minimal_agent",
            "agent_class": "MinimalAgent"
        }
        
        template = AgentTemplate.from_dict(data)
        
        assert template.template_id == "minimal_agent"
        assert template.agent_class == "MinimalAgent"
        assert template.capabilities == set()

    def test_to_dict_and_from_dict_roundtrip(self) -> None:
        """Test that to_dict and from_dict are inverses."""
        original = AgentTemplate(
            template_id="roundtrip_agent",
            agent_class="RoundtripAgent",
            capabilities={"cap1", "cap2"},
            default_config={"prompt": "test"},
            resource_requirements={"memory_mb": 256},
            max_instances=7
        )
        
        data = original.to_dict()
        restored = AgentTemplate.from_dict(data)
        
        assert restored.template_id == original.template_id
        assert restored.agent_class == original.agent_class
        assert restored.capabilities == original.capabilities
        assert restored.default_config == original.default_config
        assert restored.resource_requirements == original.resource_requirements
        assert restored.max_instances == original.max_instances

    def test_get_config_value_existing(self) -> None:
        """Test getting an existing config value."""
        template = AgentTemplate(
            template_id="test_agent",
            agent_class="TestAgent",
            default_config={"system_prompt": "Test prompt", "timeout": 30}
        )
        
        assert template.get_config_value("system_prompt") == "Test prompt"
        assert template.get_config_value("timeout") == 30

    def test_get_config_value_missing(self) -> None:
        """Test getting a missing config value returns default."""
        template = AgentTemplate(
            template_id="test_agent",
            agent_class="TestAgent",
            default_config={"existing_key": "value"}
        )
        
        assert template.get_config_value("missing_key") is None
        assert template.get_config_value("missing_key", "default") == "default"

    def test_get_resource_limit_existing(self) -> None:
        """Test getting an existing resource limit."""
        template = AgentTemplate(
            template_id="test_agent",
            agent_class="TestAgent",
            resource_requirements={"cpu_limit": 0.8, "memory_mb": 1024}
        )
        
        assert template.get_resource_limit("cpu_limit") == 0.8
        assert template.get_resource_limit("memory_mb") == 1024

    def test_get_resource_limit_missing(self) -> None:
        """Test getting a missing resource limit returns default."""
        template = AgentTemplate(
            template_id="test_agent",
            agent_class="TestAgent",
            resource_requirements={"existing_resource": 100}
        )
        
        assert template.get_resource_limit("missing_resource") is None
        assert template.get_resource_limit("missing_resource", 50) == 50

    def test_has_capability_true(self) -> None:
        """Test checking for an existing capability."""
        template = AgentTemplate(
            template_id="test_agent",
            agent_class="TestAgent",
            capabilities={"web_search", "file_analysis", "summarization"}
        )
        
        assert template.has_capability("web_search") is True
        assert template.has_capability("file_analysis") is True

    def test_has_capability_false(self) -> None:
        """Test checking for a missing capability."""
        template = AgentTemplate(
            template_id="test_agent",
            agent_class="TestAgent",
            capabilities={"web_search", "file_analysis"}
        )
        
        assert template.has_capability("code_generation") is False
        assert template.has_capability("email_sending") is False

    def test_has_capability_empty_set(self) -> None:
        """Test checking capability on template with no capabilities."""
        template = AgentTemplate(
            template_id="test_agent",
            agent_class="TestAgent"
        )
        
        assert template.has_capability("any_capability") is False

    def test_merge_config_no_overrides(self) -> None:
        """Test merging config with empty overrides."""
        template = AgentTemplate(
            template_id="test_agent",
            agent_class="TestAgent",
            default_config={"key1": "value1", "key2": "value2"}
        )
        
        result = template.merge_config({})
        
        assert result == {"key1": "value1", "key2": "value2"}

    def test_merge_config_with_overrides(self) -> None:
        """Test merging config with override values."""
        template = AgentTemplate(
            template_id="test_agent",
            agent_class="TestAgent",
            default_config={"key1": "value1", "key2": "value2"}
        )
        
        result = template.merge_config({"key2": "new_value", "key3": "value3"})
        
        assert result == {"key1": "value1", "key2": "new_value", "key3": "value3"}

    def test_merge_config_does_not_modify_original(self) -> None:
        """Test that merge_config doesn't modify the original default_config."""
        template = AgentTemplate(
            template_id="test_agent",
            agent_class="TestAgent",
            default_config={"key1": "value1"}
        )
        
        template.merge_config({"key1": "overridden"})
        
        assert template.default_config["key1"] == "value1"
