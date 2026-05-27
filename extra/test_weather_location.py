import asyncio
from jarvis_ai.llm import LocalBackend
from jarvis_ai.brain import LocalBrain
from jarvis_ai.memory import MemoryStore
from pathlib import Path

async def test_weather():
    backend = LocalBackend(assistant_name="Jarvis", owner_name="Gourav")
    memory = MemoryStore(Path("test_weather_memory.json"))
    brain = LocalBrain()
    
    async def mock_executor(n, a): return "Weather result"

    print("Testing weather extraction...")
    inputs = ["What is the weather in Delhi?", "How is the temperature in London right now?"]
    for inp in inputs:
        brain_context = brain.prepare(inp, [], memory)
        full_text = ""
        async for chunk in backend.respond(
            "Prompt", [{"role": "user", "content": inp}], [], mock_executor, memory, brain_context
        ):
            full_text += chunk
        print(f"Input: {inp} -> {full_text}")

if __name__ == "__main__":
    asyncio.run(test_weather())
