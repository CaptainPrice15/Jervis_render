import asyncio
from jarvis_ai.llm import LocalBackend
from jarvis_ai.brain import LocalBrain
from jarvis_ai.memory import MemoryStore
from pathlib import Path

async def test_power():
    backend = LocalBackend(assistant_name="Jarvis", owner_name="User", power_mode="ultra")
    memory = MemoryStore(Path("test_power_memory.json"))
    brain = LocalBrain()

    async def mock_executor(n, a): return "Success"

    print("Testing power mode response...")
    brain_context = brain.prepare("Status update", [], memory)
    full_text = ""
    async for chunk in backend.respond(
        "Prompt", [{"role": "user", "content": "Status?"}], [], mock_executor, memory, brain_context
    ):
        full_text += chunk
    print(f"Response: {full_text}")

if __name__ == "__main__":
    asyncio.run(test_power())
