#!/usr/bin/env python3
"""
Interactive test for the enhanced Jarvis AI follow-up and contextual awareness.
"""

import asyncio
from jarvis_ai.brain import LocalBrain
from jarvis_ai.memory import MemoryStore
from jarvis_ai.config import Settings
from jarvis_ai.llm import LocalBackend
from pathlib import Path

async def interactive_test():
    """Run an interactive test of the enhanced capabilities."""
    print("=== Jarvis AI Enhanced Follow-up & Contextual Awareness Test ===\n")

    # Set up memory and brain
    settings = Settings()
    settings.memory_path = Path("./test_memory.json")
    memory = MemoryStore(settings.memory_path)
    brain = LocalBrain()
    backend = LocalBackend(assistant_name="Jarvis", owner_name="User")

    # Clear any existing test data
    if settings.memory_path.exists():
        settings.memory_path.unlink()

    # Initialize fresh memory
    memory.load()

    # Simulate a conversation
    messages = []

    test_inputs = [
        "I want to learn about Python programming",
        "Can you explain it more?",
        "Write a Python code to calculate factorial",
        "Now continue with optimization",
        "What do you mean by recursion?",
        "Show me an example",
        "My name is Alice",
        "What do you know about me?",
        "Tell me more about that"
    ]

    async def mock_tool_executor(name: str, args: str) -> str:
        return "Tool executed"

    for i, user_input in enumerate(test_inputs):
        print(f"You: {user_input}")

        # Add user message to history
        messages.append({"role": "user", "content": user_input})

        # Prepare brain context
        brain_context = brain.prepare(user_input, messages[:-1], memory)

        # Get response from backend (streaming)
        print("Jarvis: ", end="", flush=True)
        full_text = ""
        async for chunk in backend.respond(
            system_prompt="You are Jarvis, a helpful AI assistant.",
            messages=messages,
            tools=[],  # Simplified for testing
            tool_executor=mock_tool_executor,
            memory=memory,
            brain_context=brain_context
        ):
            print(chunk, end="", flush=True)
            full_text += chunk
        print("\n")

        # Add assistant response to history
        messages.append({"role": "assistant", "content": full_text})

        # Commit context to memory
        brain.commit(memory, brain_context)

        # Show brain context info for debugging
        if i < len(test_inputs) - 1:  # Don't show after last input
            print(f"  [Debug] Resolved: '{brain_context.resolved_user_text}'")
            print(f"  [Debug] Topic: {brain_context.topic}, Intent: {brain_context.intent}")
            print(f"  [Debug] Focus: '{brain_context.current_focus}'")
            print()

    # Clean up
    if settings.memory_path.exists():
        settings.memory_path.unlink()

    print("=== Test completed ===")

if __name__ == "__main__":
    asyncio.run(interactive_test())
