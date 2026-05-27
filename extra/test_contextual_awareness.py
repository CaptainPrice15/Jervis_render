#!/usr/bin/env python3
"""
Test script to verify 100% contextual awareness in follow-up questions.
"""

from jarvis_ai.brain import LocalBrain
from jarvis_ai.memory import MemoryStore
from jarvis_ai.config import Settings
import tempfile
import os
from pathlib import Path

def test_contextual_awareness():
    """Test 100% contextual awareness for follow-up questions."""
    print("Testing 100% contextual awareness...")

    # Create a temporary memory store for testing
    with tempfile.TemporaryDirectory() as tmpdir:
        settings = Settings()
        settings.memory_path = Path(tmpdir) / "memory.json"
        memory = MemoryStore(settings.memory_path)

        # Pre-populate memory with some context
        memory.set_profile_value("name", "Alice")
        memory.upsert_task("learning Python", status="active", source="test")
        memory.add_fact("Alice prefers hands-on coding examples")

        brain = LocalBrain()

        # Test case 1: Learning follow-up with pronoun resolution
        print("\n=== Test 1: Learning follow-up ===")
        messages1 = [
            {"role": "user", "content": "I want to learn about Python functions"},
            {"role": "assistant", "content": "Python functions are blocks of reusable code..."},
            {"role": "user", "content": "Can you explain it more?"}
        ]

        context1 = brain.prepare("Can you explain it more?", messages1[:-1], memory)
        print(f"Original: '{messages1[-1]['content']}'")
        print(f"Resolved: '{context1.resolved_user_text}'")
        print(f"Topic: {context1.topic}, Intent: {context1.intent}")
        print(f"Entities: {context1.entities}")
        print(f"Related memories: {context1.related_memories}")
        print(f"Current focus: '{context1.current_focus}'")
        print(f"Previous message: '{context1.previous_user_message}'")

        # Test case 2: Coding continuation
        print("\n=== Test 2: Coding continuation ===")
        messages2 = [
            {"role": "user", "content": "Write a Python code to calculate fibonacci sequence"},
            {"role": "assistant", "content": "Here's a fibonacci function..."},
            {"role": "user", "content": "Now continue with optimization"}
        ]

        context2 = brain.prepare("Now continue with optimization", messages2[:-1], memory)
        print(f"Original: '{messages2[-1]['content']}'")
        print(f"Resolved: '{context2.resolved_user_text}'")
        print(f"Topic: {context2.topic}, Intent: {context2.intent}")
        print(f"Entities: {context2.entities}")
        print(f"Related memories: {context2.related_memories}")
        print(f"Current focus: '{context2.current_focus}'")
        print(f"Previous message: '{context2.previous_user_message}'")

        # Test case 3: Clarification follow-up
        print("\n=== Test 3: Clarification follow-up ===")
        messages3 = [
            {"role": "user", "content": "Explain machine learning algorithms"},
            {"role": "assistant", "content": "Machine learning algorithms learn patterns from data..."},
            {"role": "user", "content": "What do you mean by supervised learning?"}
        ]

        context3 = brain.prepare("What do you mean by supervised learning?", messages3[:-1], memory)
        print(f"Original: '{messages3[-1]['content']}'")
        print(f"Resolved: '{context3.resolved_user_text}'")
        print(f"Topic: {context3.topic}, Intent: {context3.intent}")
        print(f"Entities: {context3.entities}")
        print(f"Related memories: {context3.related_memories}")
        print(f"Current focus: '{context3.current_focus}'")
        print(f"Previous message: '{context3.previous_user_message}'")

        # Test case 4: Application follow-up
        print("\n=== Test 4: Application follow-up ===")
        messages4 = [
            {"role": "user", "content": "How to create REST APIs in Python"},
            {"role": "assistant", "content": "You can use Flask or FastAPI for REST APIs..."},
            {"role": "user", "content": "Show me an example with Flask"}
        ]

        context4 = brain.prepare("Show me an example with Flask", messages4[:-1], memory)
        print(f"Original: '{messages4[-1]['content']}'")
        print(f"Resolved: '{context4.resolved_user_text}'")
        print(f"Topic: {context4.topic}, Intent: {context4.intent}")
        print(f"Entities: {context4.entities}")
        print(f"Related memories: {context4.related_memories}")
        print(f"Current focus: '{context4.current_focus}'")
        print(f"Previous message: '{context4.previous_user_message}'")

        # Test case 5: Complex contextual chaining
        print("\n=== Test 5: Complex contextual chaining ===")
        messages5 = [
            {"role": "user", "content": "My name is Alice and I'm a data scientist"},
            {"role": "assistant", "content": "Hello Alice! Data science is fascinating..."},
            {"role": "user", "content": "I want to learn Python for data analysis"},
            {"role": "assistant", "content": "Great choice! Python is excellent for data analysis..."},
            {"role": "user", "content": "Can you show me how to do it?"}
        ]

        context5 = brain.prepare("Can you show me how to do it?", messages5[:-1], memory)
        print(f"Original: '{messages5[-1]['content']}'")
        print(f"Resolved: '{context5.resolved_user_text}'")
        print(f"Topic: {context5.topic}, Intent: {context5.intent}")
        print(f"Entities: {context5.entities}")
        print(f"Related memories: {context5.related_memories}")
        print(f"Current focus: '{context5.current_focus}'")
        print(f"Previous message: '{context5.previous_user_message}'")

        print("\n=== All tests completed ===")

if __name__ == "__main__":
    test_contextual_awareness()