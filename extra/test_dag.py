import asyncio
from jarvis_ai.config import load_settings
from jarvis_ai.memory import MemoryStore
from jarvis_ai.autonomy.executor import DAGExecutor

class MockBackend:
    async def respond(self, *args, **kwargs):
        # Return a mocked DAG JSON with parallel and dependent tasks
        yield '[{"id": "t1", "description": "Do A", "dependencies": []}, {"id": "t2", "description": "Do B", "dependencies": []}, {"id": "t3", "description": "Combine A and B", "dependencies": ["t1", "t2"]}]'

async def test():
    settings = load_settings()
    memory = MemoryStore(settings.memory_path)
    backend = MockBackend()
    executor = DAGExecutor(settings, memory, None, backend)
    
    # Mock the swarm so we don't actually call LLM during execution
    class MockSwarm:
        async def delegate_task(self, role, desc):
            await asyncio.sleep(0.5)
            return f"Finished {desc}"
    executor.swarm = MockSwarm()
    
    await executor.start_goal("complex task")
    
    # Wait for the loop to complete
    while executor.is_running:
         await asyncio.sleep(0.1)
         
    print("Final DAG state:")
    for nid, node in executor.dag.nodes.items():
        print(f"{nid}: {node.status} (Output: {node.output})")

if __name__ == "__main__":
    asyncio.run(test())
