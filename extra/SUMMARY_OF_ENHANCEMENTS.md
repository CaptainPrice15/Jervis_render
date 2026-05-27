# Enhanced Contextual Awareness and Autonomous Self-Learning

## Overview
This enhancement improves Jarvis's ability to maintain contextual awareness and autonomously initiate learning when appropriate. The system now tracks learning attempts, detects knowledge gaps, and suggests autonomous learning topics based on conversation patterns.

## Changes Made

### 1. MemoryStore Enhancements (`jarvis_ai/memory.py`)
- Added `recent_learning_attempts` field to track learning topics and outcomes
- Enhanced `save()` method to persist the new field
- Added `record_learning_attempt()` method to log learning attempts
- Added `should_attempt_learning()` method to prevent repetitive learning attempts with cooldown periods

### 2. Brain Context Enhancements (`jarvis_ai/brain.py`)
- Added `_detect_knowledge_gap()` method that analyzes conversation context to identify when autonomous learning would be beneficial
- Added `autonomous_learning_topic` field to BrainContext to pass detected learning topics
- Enhanced `prepare()` method to detect knowledge gaps and populate the autonomous learning topic
- The detection logic considers:
  - Low confidence scores (<0.3) with learning indicators
  - Follow-up questions indicating lack of understanding
  - Prevents triggering for assistant activity questions or when clear intents are already present

### 3. LLM Backend Enhancements (`jarvis_ai/llm.py`)
- Enhanced `_enhance_system_prompt_with_context()` in both LocalBackend and OpenAIBackend to include autonomous learning topics in the system prompt
- This allows the LLM to be aware of suggested learning topics and potentially act on them

### 4. Configuration (`jarvis_ai/config.py`)
- No changes needed as the new memory field is handled entirely within the MemoryStore class

### 4. Suggestion Engine Integration (`jarvis_ai/suggestion.py`)
- Integrated `autonomous_learning_topic` into the suggestion generation logic.
- Adds a high-priority suggestion when background learning is initiated, notifying the user.

### 5. Assistant Trigger (`jarvis_ai/assistant.py`)
- Implemented the background learning trigger in `reply_stream`.
- Ensures `allow_internet_learning` setting is respected.
- Logs learning attempts to trigger cooldowns and track success/failure.

## How It Works

1. **Context Analysis**: During each interaction, the Brain analyzes the conversation context to detect knowledge gaps.
2. **Learning Detection**: If a gap is detected (low confidence + clarification markers, or explicit learning request), a topic is identified.
3. **Cooldown Check**: The `MemoryStore` checks if this topic has been attempted recently (1-hour cooldown).
4. **Background Execution**: If learning is needed and not on cooldown, `JarvisAssistant` spawns a background task to research the topic.
5. **User Notification**: The `SuggestionEngine` adds a hint to the response, informing the user that learning is in progress.
6. **Result Storage**: Once complete, the learned skill and sources are saved to memory, and a success/failure log is recorded.

## Benefits
- Truly autonomous behavior where the assistant identifies its own limitations.
- Prevents repetitive, redundant research attempts.
- Maintains user awareness of background activities through the suggestion system.
- Builds a richer knowledge base over time without constant user direction.

## Future Enhancements
- Refine topic similarity detection for more robust cooldowns.
- Implement proactive summaries when background learning finishes during a session.
- Add user controls to cancel or prioritize specific background learning tasks.