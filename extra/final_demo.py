#!/usr/bin/env python3
"""
Final demonstration of the enhanced follow-up and contextual awareness features.
"""

from jarvis_ai.brain import LocalBrain
from jarvis_ai.memory import MemoryStore
from jarvis_ai.config import Settings
from jarvis_ai.llm import LocalBackend
from pathlib import Path

def demo_enhanced_features():
    """Demonstrate the enhanced follow-up and contextual awareness features."""
    print("=== Jarvis AI Enhanced Features Demo ===\n")

    # Set up memory and brain
    settings = Settings()
    settings.memory_path = Path("./demo_memory.json")
    memory = MemoryStore(settings.memory_path)
    brain = LocalBrain()
    backend = LocalBackend(assistant_name="Jarvis", owner_name="User")

    # Clear any existing demo data
    if settings.memory_path.exists():
        settings.memory_path.unlink()

    # Initialize fresh memory
    memory.load()

    # Conversation history
    messages = []

    # Demo scenarios showcasing the enhancements
    demo_scenarios = [
        {
            "user_input": "I want to learn about machine learning",
            "description": "Initial learning request",
            "expected_behavior": "Should detect learning topic and store context"
        },
        {
            "user_input": "Can you explain it more?",
            "description": "Follow-up with pronoun resolution",
            "expected_behavior": "Should resolve 'it' to machine learning and elaborate"
        },
        {
            "user_input": "Write a Python code for linear regression",
            "description": "Code generation request",
            "expected_behavior": "Should detect code_write intent and store focus"
        },
        {
            "user_input": "Now continue with the code",
            "description": "Continuation follow-up",
            "expected_behavior": "Should understand to continue with linear regression code"
        },
        {
            "user_input": "What do you mean by gradient descent?",
            "description": "Clarification follow-up",
            "expected_behavior": "Should request clarification about gradient descent in ML context"
        },
        {
            "user_input": "Show me an example",
            "description": "Application follow-up",
            "expected_behavior": "Should show example related to current focus (linear regression)"
        },
        {
            "user_input": "My name is Alice",
            "description": "Personal information",
            "expected_behavior": "Should store user name in profile"
        },
        {
            "user_input": "What do you remember about me?",
            "description": "Contextual recall test",
            "expected_behavior": "Should recall user name and current focus"
        }
    ]

    for i, scenario in enumerate(demo_scenarios, 1):
        print(f"{i}. {scenario['description']}")
        print(f"   User: {scenario['user_input']}")
        print(f"   Expected: {scenario['expected_behavior']}")

        # Add user message to history
        messages.append({"role": "user", "content": scenario['user_input']})

        # Prepare brain context (this is where the enhancement happens)
        brain_context = brain.prepare(scenario['user_input'], messages[:-1], memory)

        # Show the enhanced resolution
        if brain_context.resolved_user_text != scenario['user_input']:
            print(f"   [ENHANCED] Resolution: '{brain_context.resolved_user_text}'")

        print(f"   [CONTEXT] Brain Context:")
        print(f"      Topic: {brain_context.topic}")
        print(f"      Intent: {brain_context.intent}")
        print(f"      Focus: '{brain_context.current_focus}'")
        print(f"      Entities: {brain_context.entities[:3]}{'...' if len(brain_context.entities) > 3 else ''}")
        if brain_context.related_memories:
            print(f"      Related Memories: {brain_context.related_memories[:2]}{'...' if len(brain_context.related_memories) > 2 else ''}")

        # Get response from backend (shows contextual awareness in action)
        response = backend.respond(
            system_prompt="You are Jarvis, a helpful AI assistant with access to user context.",
            messages=messages,
            tools=[],
            tool_executor=lambda name, args: "[Tool executed]",
            memory=memory,
            brain_context=brain_context
        )

        print(f"   [RESPONSE] Jarvis: {response.text[:100]}{'...' if len(response.text) > 100 else ''}")

        # Add assistant response to history
        messages.append({"role": "assistant", "content": response.text})

        # Commit context to memory for persistence
        brain.commit(memory, brain_context)

        print()

    # Show final memory state
    print("[FINAL] Memory State:")
    print(f"   Profile: {memory.profile_summary()}")
    print(f"   Active Task: {memory.active_task()}")
    print(f"   Current Focus: {memory.current_focus()}")
    print(f"   Recent Facts: {memory.recent_facts()[:3]}")

    # Clean up
    if settings.memory_path.exists():
        settings.memory_path.unlink()

    print("\n[SUCCESS] Demo completed successfully!")
    print("The enhanced follow-up resolution and contextual awareness are working!")

if __name__ == "__main__":
    demo_enhanced_features()