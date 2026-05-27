"""Quick test for new agent orchestration components."""
import asyncio
import sys
import os
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))
os.chdir(project_root)


def test_imports():
    """Test that all new modules import correctly."""
    print("Testing imports...")
    
    from jarvis_ai.agents import (
        AgentFactory,
        AgentCommunicationBus,
        AgentMessage,
        MessageResponse,
        SupervisorAgent,
        CoordinationPlan,
        ProgressEvent,
        Strategy,
        AgentSkillMemory,
        SuccessPattern,
        ToolNegotiator,
        ToolGrant,
        AgentOrchestrator,
        OrchestrationResult,
    )
    
    from jarvis_ai.autonomy import (
        SelfCorrectingExecutor,
        FailureAnalysis,
        RecoveryAction,
    )
    
    from jarvis_ai.brain import PlanEvaluation
    
    print("  [OK] All imports successful")
    return True


def test_comm_bus():
    """Test AgentCommunicationBus basic operations."""
    print("Testing AgentCommunicationBus...")
    
    from jarvis_ai.agents import AgentCommunicationBus, AgentMessage
    
    bus = AgentCommunicationBus()
    bus.register_agent("test_agent")
    
    msg = AgentMessage(
        from_agent="sender",
        to_agent="test_agent",
        message_type="test",
        payload={"key": "value"},
    )
    
    # Sync test
    result = asyncio.run(bus.send(msg))
    assert result == True, "Message send failed"
    
    stats = bus.get_stats()
    assert "test_agent" in stats["registered_agents"]
    
    print("  [OK] Communication bus works")
    return True


def test_skill_memory():
    """Test AgentSkillMemory operations."""
    print("Testing AgentSkillMemory...")
    
    from jarvis_ai.agents import AgentSkillMemory
    import tempfile
    
    with tempfile.TemporaryDirectory() as tmpdir:
        memory = AgentSkillMemory(storage_path=Path(tmpdir))
        
        # Record success
        memory.record_success(
            agent_name="researcher",
            task="Test task for research",
            approach="Used web search",
            result="Found results",
            duration_seconds=5.0,
        )
        
        # Get suggestion
        suggestion = memory.suggest_approach(
            agent_name="researcher",
            task="Another test task for research",
        )
        
        # Get stats
        stats = memory.get_agent_stats("researcher")
        assert stats is not None
        assert stats.total_tasks == 1
        assert stats.successful_tasks == 1
    
    print("  [OK] Skill memory works")
    return True


def test_tool_negotiator():
    """Test ToolNegotiator operations."""
    print("Testing ToolNegotiator...")
    
    from jarvis_ai.agents import ToolNegotiator
    from jarvis_ai.tools import ToolRegistry
    
    registry = ToolRegistry()
    negotiator = ToolNegotiator(registry)
    
    # Negotiate tools
    grant = negotiator.negotiate_tools(
        agent_name="test_researcher",
        role="researcher",
        task="Search for information and read files",
    )
    
    assert "web_search" in grant.tools or len(grant.tools) > 0
    
    # Available roles
    available = negotiator.get_available_tools("researcher")
    assert len(available) > 0
    
    print("  [OK] Tool negotiator works")
    return True


def test_self_correction():
    """Test SelfCorrectingExecutor operations."""
    print("Testing SelfCorrectingExecutor...")
    
    from jarvis_ai.autonomy import SelfCorrectingExecutor
    from jarvis_ai.autonomy.dag import TaskNode
    
    executor = SelfCorrectingExecutor()
    
    node = TaskNode(
        id="test_task",
        description="Test task",
        assigned_role="generalist",
    )
    
    # Analyze failure
    analysis = executor.analyze_failure(
        node=node,
        error="Timeout after 30 seconds",
        context={},
    )
    
    assert analysis.error_type == "timeout"
    assert analysis.is_recoverable == True
    
    # Get recovery action
    action = executor.get_recovery_action(analysis)
    assert action.action in ["retry", "retry_modified"]
    
    print("  [OK] Self correction works")
    return True


def test_plan_evaluation():
    """Test PlanEvaluation in brain."""
    print("Testing PlanEvaluation...")
    
    from jarvis_ai.brain import PlanEvaluation, BrainContext
    
    eval_result = PlanEvaluation(
        feasibility_score=0.8,
        risk_factors=["external_api"],
        alternative_approaches=["Use cached data"],
        resource_estimate={"estimated_time_seconds": 30},
        recommended_strategy="parallel",
        estimated_steps=3,
    )
    
    assert eval_result.feasibility_score == 0.8
    assert len(eval_result.risk_factors) == 1
    
    print("  [OK] Plan evaluation works")
    return True


def test_agent_factory():
    """Test AgentFactory basic operations."""
    print("Testing AgentFactory...")
    
    from jarvis_ai.agents import AgentFactory
    from jarvis_ai.tools import ToolRegistry
    from jarvis_ai.memory import MemoryStore
    
    registry = ToolRegistry()
    memory = MemoryStore.__new__(MemoryStore)  # Mock, don't initialize
    
    factory = AgentFactory(
        memory=memory,
        tools=registry,
        backend=None,  # Can't execute without backend
        max_concurrent_agents=3,
    )
    
    # Check available roles
    roles = factory.get_available_roles()
    assert len(roles) >= 6  # researcher, coder, analyst, writer, automation, generalist
    
    print("  [OK] Agent factory works")
    return True


def main():
    """Run all tests."""
    print("\n=== Agent Orchestration Tests ===\n")
    
    tests = [
        test_imports,
        test_comm_bus,
        test_skill_memory,
        test_tool_negotiator,
        test_self_correction,
        test_plan_evaluation,
        test_agent_factory,
    ]
    
    passed = 0
    failed = 0
    
    for test in tests:
        try:
            if test():
                passed += 1
        except Exception as e:
            print(f"  X {test.__name__} failed: {e}")
            failed += 1
    
    print(f"\n=== Results: {passed} passed, {failed} failed ===\n")
    return failed == 0


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
