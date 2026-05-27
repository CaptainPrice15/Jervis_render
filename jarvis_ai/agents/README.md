# Multi-Agent Orchestration System

This module provides enhanced agentic AI capabilities for Jervis, including:

## Components

### 1. AgentFactory (`factory.py`)
Dynamic agent spawning with resource management.

```python
from jarvis_ai.agents import AgentFactory

factory = AgentFactory(
    memory=memory,
    tools=tools,
    backend=backend,
    max_concurrent_agents=5,
)

# Spawn a researcher agent
agent_id = await factory.spawn_agent(
    role="researcher",
    goal="Research FastAPI best practices",
)

# Get the result
result = await factory.get_result(agent_id)
```

Available roles: `researcher`, `coder`, `analyst`, `writer`, `automation`, `generalist`

### 2. AgentCommunicationBus (`protocol.py`)
Priority-based inter-agent messaging.

```python
from jarvis_ai.agents import AgentCommunicationBus, AgentMessage

bus = AgentCommunicationBus()
bus.register_agent("researcher_1")
bus.register_agent("coder_1")

# Send message
msg = AgentMessage(
    from_agent="researcher_1",
    to_agent="coder_1",
    message_type="request",
    payload={"task": "implement this API"},
    requires_response=True,
)
await bus.send(msg)

# Receive
received = await bus.receive("coder_1")
```

### 3. SupervisorAgent (`supervisor.py`)
Coordinates multi-agent task execution.

```python
from jarvis_ai.agents import SupervisorAgent

supervisor = SupervisorAgent(
    memory=memory,
    tools=tools,
    backend=backend,
    factory=factory,
)

# Create plan
plan = await supervisor.create_plan(
    "Research REST APIs and create a simple implementation"
)

# Execute with progress tracking
async for event in supervisor.execute_plan(plan):
    print(f"{event.event_type}: {event.agent_id} - {event.progress_percent}%")
```

### 4. AgentSkillMemory (`learning.py`)
Per-agent learning from task completions.

```python
from jarvis_ai.agents import AgentSkillMemory

skill_memory = AgentSkillMemory()

# Record success
skill_memory.record_success(
    agent_name="researcher",
    task="Research Python async patterns",
    approach="Used web_search with multiple queries",
    result="Found 5 relevant articles...",
)

# Get suggestion for similar task
approach = skill_memory.suggest_approach(
    agent_name="researcher",
    task="Research Python generators",
)
```

### 5. ToolNegotiator (`tool_negotiation.py`)
Dynamic tool capability negotiation.

```python
from jarvis_ai.agents import ToolNegotiator

negotiator = ToolNegotiator(tools)

# Negotiate tools for a task
grant = negotiator.negotiate_tools(
    agent_name="researcher_1",
    role="researcher",
    task="Search for documentation and save to file",
)

print(f"Granted tools: {grant.tools}")
```

### 6. SelfCorrectingExecutor (`self_correction.py`)
Failure analysis and recovery.

```python
from jarvis_ai.autonomy import SelfCorrectingExecutor

executor = SelfCorrectingExecutor(backend=backend)

# Analyze failure
analysis = executor.analyze_failure(
    node=task_node,
    error="Timeout after 30 seconds",
    context={},
)

# Get recovery action
action = executor.get_recovery_action(analysis)
# action.action: "retry", "retry_modified", "redelegate", "skip", "abort"
```

### 7. AgentOrchestrator (`orchestration.py`)
High-level integration of all components.

```python
from jarvis_ai.agents import AgentOrchestrator

orchestrator = AgentOrchestrator(
    memory=memory,
    tools=tools,
    backend=backend,
    bus=event_bus,
)

# Execute complex goal
result = await orchestrator.execute_goal(
    "Research FastAPI authentication and implement a basic example"
)

print(f"Success: {result.success}")
print(f"Strategy: {result.strategy_used}")
print(f"Agents used: {result.agents_used}")

# Quick delegation
result = await orchestrator.delegate_to_agent(
    role="coder",
    task="Write a function to calculate fibonacci",
)

# Parallel delegation
results = await orchestrator.delegate_parallel([
    ("researcher", "Research Python asyncio"),
    ("researcher", "Research Python threading"),
])
```

## Tools Integration

The orchestration system adds these tools to the Jervis tool registry:

- `orchestrate_goal`: Execute complex multi-step goals
- `delegate_to_agent`: Delegate a task to a specialist agent
- `list_agent_roles`: List available agent roles
- `get_orchestration_status`: Get system status

## Meta-Cognitive Planning

The brain now includes plan evaluation:

```python
from jarvis_ai.brain import LocalBrain

brain = LocalBrain()
context = brain.prepare(user_text, messages, memory)

# Access plan evaluation
if context.plan_evaluation:
    print(f"Feasibility: {context.plan_evaluation.feasibility_score}")
    print(f"Risks: {context.plan_evaluation.risk_factors}")
    print(f"Strategy: {context.plan_evaluation.recommended_strategy}")
```

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                     MASTER ASSISTANT                         │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────┐  │
│  │   Brain     │  │   Memory    │  │   AgentOrchestrator │  │
│  │ (Reasoning) │  │  (Graph)    │  │   (Integration)     │  │
│  └─────────────┘  └─────────────┘  └─────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
                              │
              ┌───────────────┼───────────────┐
              ▼               ▼               ▼
┌──────────────────┐  ┌──────────────┐  ┌──────────────────┐
│   Supervisor     │  │   Comm Bus   │  │  SelfCorrection  │
│  (Coordinator)   │  │ (Messaging)  │  │  (Recovery)      │
└──────────────────┘  └──────────────┘  └──────────────────┘
              │               │               │
              └───────────────┼───────────────┘
                              ▼
    ┌─────────────────────────────────────────────────────────┐
    │                    AgentFactory                          │
    │  (Resource Management + Dynamic Spawning)                │
    └─────────────────────────────────────────────────────────┘
                              │
    ┌─────────┬─────────┬─────────┬─────────┬─────────┬───────┐
    │Research │  Coder  │ Analyst │ Writer  │Automation│ etc. │
    │ Agent   │  Agent  │  Agent  │ Agent   │  Agent  │       │
    └─────────┴─────────┴─────────┴─────────┴─────────┴───────┘
```
