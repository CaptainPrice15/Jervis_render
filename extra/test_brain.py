#!/usr/bin/env python3

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '.'))

from jarvis_ai.brain import LocalBrain
from jarvis_ai.memory import MemoryStore
from jarvis_ai.config import Settings
from pathlib import Path

# Create a temporary memory file for testing
test_memory_path = Path("./test_memory.json")
if test_memory_path.exists():
    test_memory_path.unlink()

# Create settings
settings = Settings()
settings.memory_path = test_memory_path

# Initialize brain and memory
brain = LocalBrain()
memory = MemoryStore(settings.memory_path)
memory.load()

# Test the brain's prepare method with various inputs
print("Testing brain functionality...")

# Test 1: Basic learning request
messages = [{"role": "user", "content": "I want to learn about Python"}]
context = brain.prepare("I want to learn about Python", messages, memory)
print(f"Learning request - Topic: {context.topic}, Intent: {context.intent}, Focus: {context.current_focus}")

# Test 2: Follow-up with pronouns
messages = [
    {"role": "user", "content": "I want to learn about Python"},
    {"role": "assistant", "content": "Sure! Python is a great language to learn."},
    {"role": "user", "content": "Can you explain it more?"}
]
context = brain.prepare("Can you explain it more?", messages, memory)
print(f"Follow-up - Raw: {context.raw_user_text}, Resolved: {context.resolved_user_text}")

# Test 3: Coding request
messages = [{"role": "user", "content": "Write a Python code to calculate factorial"}]
context = brain.prepare("Write a Python code to calculate factorial", messages, memory)
print(f"Coding request - Topic: {context.topic}, Intent: {context.intent}, Focus: {context.current_focus}")

# Test 4: Learning request with specific topic
messages = [{"role": "user", "content": "Teach me about machine learning"}]
context = brain.prepare("Teach me about machine learning", messages, memory)
print(f"Learning request 2 - Topic: {context.topic}, Intent: {context.intent}, Focus: {context.current_focus}")

# Clean up
if test_memory_path.exists():
    test_memory_path.unlink()

print("All tests completed successfully!")