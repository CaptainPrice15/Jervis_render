#!/usr/bin/env python3
"""
Test script to verify enhanced follow-up functionality in the Jarvis AI brain module.
"""

from jarvis_ai.brain import LocalBrain
from jarvis_ai.memory import MemoryStore
from jarvis_ai.config import Settings
import tempfile
import os

def test_enhanced_followup():
    """Test enhanced follow-up detection and resolution."""
    print("Testing enhanced follow-up functionality...")

    # Create a temporary memory store for testing
    with tempfile.TemporaryDirectory() as tmpdir:
        settings = Settings()
        settings.memory_path = os.path.join(tmpdir, "memory.json")
        memory = MemoryStore(settings.memory_path)

        brain = LocalBrain()

        # Test case 1: Basic follow-up with pronoun
        messages1 = [
            {"role": "user", "content": "I want to learn about Python programming"},
            {"role": "assistant", "content": "Great! Python is a versatile language..."},
            {"role": "user", "content": "Can you explain it more?"}
        ]

        context1 = brain.prepare("Can you explain it more?", messages1[:-1], memory)
        print(f"Test 1 - Original: 'Can you explain it more?'")
        print(f"Test 1 - Resolved: '{context1.resolved_user_text}'")
        print(f"Test 1 - Topic: {context1.topic}, Intent: {context1.intent}")
        print()

        # Test case 2: Continuation follow-up
        messages2 = [
            {"role": "user", "content": "Write a Python code to calculate factorial"},
            {"role": "assistant", "content": "Here's a factorial function..."},
            {"role": "user", "content": "Now continue with the code"}
        ]

        context2 = brain.prepare("Now continue with the code", messages2[:-1], memory)
        print(f"Test 2 - Original: 'Now continue with the code'")
        print(f"Test 2 - Resolved: '{context2.resolved_user_text}'")
        print(f"Test 2 - Topic: {context2.topic}, Intent: {context2.intent}")
        print()

        # Test case 3: Elaboration follow-up
        messages3 = [
            {"role": "user", "content": "Explain how recursion works"},
            {"role": "assistant", "content": "Recursion is a programming technique..."},
            {"role": "user", "content": "Please elaborate on this"}
        ]

        context3 = brain.prepare("Please elaborate on this", messages3[:-1], memory)
        print(f"Test 3 - Original: 'Please elaborate on this'")
        print(f"Test 3 - Resolved: '{context3.resolved_user_text}'")
        print(f"Test 3 - Topic: {context3.topic}, Intent: {context3.intent}")
        print()

        # Test case 4: Application follow-up
        messages4 = [
            {"role": "user", "content": "How to create a web scraper in Python"},
            {"role": "assistant", "content": "You can use BeautifulSoup or Scrapy..."},
            {"role": "user", "content": "Show me an example"}
        ]

        context4 = brain.prepare("Show me an example", messages4[:-1], memory)
        print(f"Test 4 - Original: 'Show me an example'")
        print(f"Test 4 - Resolved: '{context4.resolved_user_text}'")
        print(f"Test 4 - Topic: {context4.topic}, Intent: {context4.intent}")
        print()

        # Test case 5: Complex follow-up with multiple context
        messages5 = [
            {"role": "user", "content": "My name is Alice and I'm working on a data analysis project"},
            {"role": "assistant", "content": "Hello Alice! Data analysis sounds interesting..."},
            {"role": "user", "content": "What do you know about me?"},
            {"role": "assistant", "content": "You mentioned your name is Alice..."},
            {"role": "user", "content": "Tell me more about that project"}
        ]

        context5 = brain.prepare("Tell me more about that project", messages5[:-1], memory)
        print(f"Test 5 - Original: 'Tell me more about that project'")
        print(f"Test 5 - Resolved: '{context5.resolved_user_text}'")
        print(f"Test 5 - Topic: {context5.topic}, Intent: {context5.intent}")
        print(f"Test 5 - Focus: '{context5.current_focus}'")
        print()

        print("All enhanced follow-up tests completed!")

if __name__ == "__main__":
    test_enhanced_followup()