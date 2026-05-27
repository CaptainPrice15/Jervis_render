import asyncio
from jarvis_ai.config import load_settings
from jarvis_ai.memory import MemoryStore
from jarvis_ai.bus import EventBus, Event
from jarvis_ai.actors.knowledge import KnowledgeGraphActor

class MockBackend:
    async def respond(self, *args, **kwargs):
        yield '[{"source": "Gourab", "relation": "WORKS_ON", "target": "Jervis"}]'

async def test():
    settings = load_settings()
    memory = MemoryStore(settings.memory_path)
    # Clear existing graph for clean test
    memory.nodes = {}
    memory.edges = []
    
    backend = MockBackend()
    actor = KnowledgeGraphActor(memory, backend)
    bus = EventBus()
    await bus.start()
    await actor.start(bus)
    await bus.emit("user.input", "test", {"text": "Gourab works on Jervis"})
    await asyncio.sleep(1) # wait for background task
    print("Nodes:", list(memory.nodes.keys()))
    print("Edges:", [(e.source, e.relation, e.target) for e in memory.edges])

if __name__ == "__main__":
    asyncio.run(test())
