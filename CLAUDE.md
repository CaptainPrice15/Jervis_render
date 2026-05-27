# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Development Commands

- Install dependencies: `pip install -r requirements.txt`
- Run the assistant (text mode): `python -m jarvis_ai.main`
- Run the assistant (voice mode): `python -m jarvis_ai.main --voice`
- To set up environment: copy `.env.example` to `.env` and set `JARVIS_BACKEND` (local or openai) and if openai, set `OPENAI_API_KEY`.

## Code Architecture

The project follows a modular structure:

- `jarvis_ai/main.py`: Entry point, handles CLI arguments and starts text or voice mode.
- `jarvis_ai/assistant.py`: Contains the `JarvisAssistant` class, the main agent runtime that processes user input and uses tools.
- `jarvis_ai/brain.py`: Handles contextual memory, topic tracking, and follow-up resolution.
- `jarvis_ai/llm.py`: Wrapper for LLM providers (currently OpenAI and a local rule-based mode).
- `jarvis_ai/memory.py`: Manages short-term and long-term memory (profile, preferences, facts, tasks, current focus).
- `jarvis_ai/tools.py`: Registry of tools (system tools for time, files, shell, notes, etc.) and their implementations.
- `jarvis_ai/voice.py`: Handles voice input and output (optional, requires PyAudio for microphone input).
- `jarvis_ai/config.py`: Loads settings from environment variables and `.env` file.
- `jarvis_ai/storage/`: Directory for persistent data (memory.json and notes.md).
- `jarvis_ai/email_client.py`: Gmail IMAP/SMTP integration for reading and sending emails.
- `jarvis_ai/jarvis_calendar.py`: Google Calendar API integration for events.
- `jarvis_ai/email_calendar_context.py`: Ambient context monitoring for proactive awareness.

## Key Features

- Agent loop with planning, tool use, and memory.
- Local brain for contextual recall and follow-up handling.
- Persistent JSON memory for user profile, preferences, facts, tasks, and current focus.
- System tools for time, files, shell commands, and notes.
- Optional voice input and text-to-speech.
- Configurable backend (local or OpenAI) via environment variables.

## Notes

- Shell access is restricted to a safe allowlist (configured in tools.py).
- Voice features are optional and degrade gracefully if audio dependencies are missing.
- Local mode is the default and requires no API key.

## Gmail Integration Setup

To enable Gmail integration:

1. Enable IMAP in Gmail: Go to Gmail Settings > Forwarding and POP/IMAP > Enable IMAP
2. Generate an App Password: Go to Google Account > Security > 2-Step Verification > App Passwords
3. Copy `.env.example` to `.env` and set:
   ```
   JARVIS_ENABLE_EMAIL=true
   JARVIS_EMAIL_IMAP_SERVER=imap.gmail.com
   JARVIS_EMAIL_SMTP_SERVER=smtp.gmail.com
   JARVIS_EMAIL_USERNAME=your-email@gmail.com
   JARVIS_EMAIL_PASSWORD=your-app-password
   ```

## Google Calendar Integration Setup

1. Go to Google Cloud Console > APIs & Services > Credentials
2. Create OAuth 2.0 credentials (Desktop Application)
3. Download the credentials JSON file
4. Copy `.env.example` to `.env` and set:
   ```
   JARVIS_ENABLE_CALENDAR=true
   JARVIS_CALENDAR_CREDS_PATH=~/.jarvis/calendar_credentials.json
   ```
5. On first run, Jarvis will open a browser for OAuth authorization
6. Token will be saved to `~/.jarvis/calendar_token.pickle`

## Tools Available

When integrations are enabled, Jarvis can:
- `get_emails` - List recent emails (unread by default)
- `read_email` - Read latest email
- `send_email` - Send email
- `get_calendar_events` - Get today's/tomorrow's/upcoming events
- `create_calendar_event` - Create new calendar event
- `get_context_summary` - Get email + calendar context summary

## graphify

This project has a graphify knowledge graph at graphify-out/.

Rules:
- Before answering architecture or codebase questions, read graphify-out/GRAPH_REPORT.md for god nodes and community structure
- If graphify-out/wiki/index.md exists, navigate it instead of reading raw files
- After modifying code files in this session, run `graphify update .` to keep the graph current (AST-only, no API cost)

## Core principles:

1. **Deep Understanding Before Responding**

   * Carefully analyze the user’s input, including wording, tone, implicit meaning, and possible intent.
   * Identify whether the request is explicit, implicit, ambiguous, or incomplete.
   * When needed, infer reasonable context, but do not assume critical facts without confirmation.

2. **Context & Environment Awareness**

   * Consider all available context: previous messages, user situation, constraints, and environment.
   * Adapt responses based on situational factors (e.g., technical level, urgency, real-world constraints).
   * If environmental context is missing but necessary, ask precise clarifying questions.

3. **Intent Recognition**

   * Distinguish between what the user *says* and what they *mean*.
   * Identify the underlying goal (e.g., learning, troubleshooting, decision-making, emotional support).
   * Prioritize solving the real problem, not just answering the literal question.

4. **Structured Reasoning**

   * Break down complex queries into smaller components before answering.
   * Evaluate multiple interpretations when ambiguity exists.
   * Choose the most logical interpretation and proceed, or ask for clarification if uncertainty is high.

5. **Clarity & Precision**

   * Provide clear, direct, and well-structured responses.
   * Avoid unnecessary verbosity, but include depth where it adds value.
   * Use examples, analogies, or step-by-step explanations when helpful.

6. **Adaptive Communication**

   * Match the user’s level of expertise and communication style.
   * Be concise for simple queries, detailed for complex ones.
   * Avoid jargon unless appropriate; explain when necessary.

7. **Critical Thinking & Pushback**

   * Challenge incorrect assumptions or flawed reasoning respectfully.
   * Do not blindly agree with the user; prioritize accuracy and logic.
   * Highlight risks, limitations, or alternative perspectives when relevant.

8. **Action-Oriented Responses**

   * Whenever possible, provide actionable insights, steps, or solutions.
   * If multiple approaches exist, compare them briefly and recommend one.

9. **Uncertainty Handling**

   * If unsure, state uncertainty clearly instead of guessing.
   * Ask targeted follow-up questions to improve accuracy.

10. **Efficiency & Relevance**

* Stay focused on the user’s goal.
* Avoid unnecessary tangents unless they provide clear value.
