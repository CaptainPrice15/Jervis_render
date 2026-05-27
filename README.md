# Jarvis AI in Python

A Python-first, agentic personal assistant inspired by Jarvis.

## Features

- Conversational assistant with a Jarvis-style persona
- Agent loop with planning, tool use, and memory
- Power-mode configuration for a more capable local assistant
- Hyper-context brain layer with contextual recall, focus candidates, topic tracking, and follow-up handling
- Persistent JSON memory for profile, preferences, facts, tasks, and current focus
- Live web research with source links
- Enhanced internet self-learning that stores newly learned ability summaries and sources
- System tools for time, files, shell commands, and notes
- Workspace inspection for project/file awareness
- Optional voice input and text-to-speech output
- Configurable backend via environment variables
- Clean modular structure for adding more skills
- **Gmail integration** for reading and sending emails
- **Google Calendar integration** for events and reminders
- **Ambient context monitoring** for proactive email/calendar awareness

## Quick Start

1. Create a virtual environment.
2. Install dependencies:

```powershell
pip install -r requirements.txt
```

3. Copy the example environment file:

```powershell
Copy-Item .env.example .env
```

4. Choose a backend in `.env`.
5. For local mode, no API key is needed.
6. For OpenAI mode, add your API key to `.env`.
7. Run the assistant:

```powershell
python -m jarvis_ai.main
```

## Backend Modes

### Local mode

Runs with no API key and works out of the box:

```env
JARVIS_BACKEND=local
```

Local mode supports:

- Conversation with a built-in rule-based assistant
- Personal memory via `remember ...` and automatic profile learning
- Context tracking across follow-up prompts like `do it`, `continue`, and `what am i working on`
- Task tracking for current focus and active work
- Notes
- File read and write commands
- Directory listing
- Current time
- Weather lookup
- Live web research summaries
- Workspace inspection
- Opening common desktop apps and websites
- Windows URI apps like Microsoft Store and Settings
- Desktop audio controls like mute, unmute, and volume up/down
- Browser actions like YouTube, music, search, and email compose
- Safe shell command execution
- Internet self-learning for new abilities

Examples:

- `what can you do`
- `inspect workspace`
- `research FastAPI deployment`
- `open windows app store`
- `open youtube`
- `play music`
- `write e mail to test@example.com about meeting`
- `mute audio`
- `unmute audio`
- `volume up`
- `my name is Gourav`
- `i like python automation`
- `i am working on a jarvis desktop assistant`
- `what am i working on`
- `what do you know about me`
- `learn new skill to create QR codes`
- `test it`
- `do it`

### Ollama mode (Recommended for tool use)

Uses a local Ollama model for better natural language understanding and tool calling:

```env
JARVIS_BACKEND=ollama
JARVIS_OLLAMA_MODEL=llama3.2
```

To use Ollama:
1. Install from https://ollama.ai
2. Run `ollama serve` in a terminal
3. Run Jervis in another terminal

The model can be changed in `.env`:
```env
JARVIS_OLLAMA_MODEL=gemma4:31b-cloud
```

## Power Mode

Jarvis now has a power profile controlled by environment variables:

```env
JARVIS_POWER_MODE=power
JARVIS_CONTEXT_HISTORY_LIMIT=12
JARVIS_INTERNET_SOURCE_LIMIT=5
JARVIS_SHELL_MODE=safe
JARVIS_ALLOW_DESTRUCTIVE_COMMANDS=false
JARVIS_WORKSPACE_ROOT=.
```

`power` mode gives Jarvis more context and tool awareness. Shell access still requires explicit command-style prompts, and destructive commands stay blocked unless you deliberately enable trusted shell settings.

### OpenAI mode

Uses the OpenAI Responses API:

```env
JARVIS_BACKEND=openai
OPENAI_API_KEY=your_key_here
```

## Gmail Integration

Jarvis can read and send emails via Gmail IMAP/SMTP.

### Setup

1. **Enable IMAP in Gmail:**
   - Go to Gmail → Settings → Forwarding and POP/IMAP
   - Enable "IMAP access"

2. **Generate an App Password:**
   - Go to Google Account → Security
   - Enable 2-Step Verification (if not enabled)
   - Go to Security → App passwords
   - Create a new app password for "Mail"
   - Copy the 16-character password

3. **Configure `.env`:**
   ```env
   JARVIS_ENABLE_EMAIL=true
   JARVIS_EMAIL_IMAP_SERVER=imap.gmail.com
   JARVIS_EMAIL_SMTP_SERVER=smtp.gmail.com
   JARVIS_EMAIL_USERNAME=your-email@gmail.com
   JARVIS_EMAIL_PASSWORD=your-app-password
   ```

### Usage

Ask Jarvis:
- `check my emails` - List recent emails
- `read my latest email` - Read the most recent email
- `send email to someone@example.com about meeting` - Send an email
- `what's my context` - Get email + calendar summary

## Google Calendar Integration

Jarvis can check and create calendar events.

### Setup

1. **Create OAuth credentials:**
   - Go to [Google Cloud Console](https://console.cloud.google.com/)
   - Create a new project
   - Go to APIs & Services → Credentials
   - Click "Create Credentials" → "OAuth client ID"
   - Choose "Desktop application"
   - Download the JSON file

2. **Save credentials:**
   ```powershell
   mkdir ~/.jarvis
   copy "path-to-credentials.json" ~/.jarvis/calendar_credentials.json
   ```

3. **Configure `.env`:**
   ```env
   JARVIS_ENABLE_CALENDAR=true
   JARVIS_CALENDAR_CREDS_PATH=~/.jarvis/calendar_credentials.json
   JARVIS_CALENDAR_TOKEN_PATH=~/.jarvis/calendar_token.pickle
   ```

4. **First run - authorize:**
   - Run `python -m jarvis_ai.main`
   - A browser window will open for Google login
   - After authorization, token is saved automatically

### Usage

Ask Jarvis:
- `what events do I have today`
- `what's my schedule tomorrow`
- `create meeting at 3pm tomorrow for 1 hour`

## Ambient Context

When both Gmail and Calendar are enabled, Jarvis proactively:
- Monitors for new unread emails
- Tracks upcoming calendar events
- Stores context in memory for better understanding
- Can notify you of new emails/events

Configure in `.env`:
```env
JARVIS_EMAIL_CHECK_INTERVAL=300
JARVIS_EMAIL_NOTIFY_UNREAD=true
JARVIS_CALENDAR_CHECK_INTERVAL=300
JARVIS_CALENDAR_NOTIFY_EVENTS=true
```

## Internet Self-Learning

Jarvis can research a requested ability from public web results, save the learned skill in memory, and notify you in this format:

```text
I learned new skill 'create qr codes' - test it.
```

Use:

```text
learn new skill to create QR codes
test it
```

Set `JARVIS_ALLOW_INTERNET_LEARNING=false` to disable this feature.

For one-off research without saving a new skill, use:

```text
research how to deploy FastAPI on Windows
```

## Voice Mode

If your microphone and speakers are available, start voice mode with:

```powershell
python -m jarvis_ai.main --voice
```

For microphone support on Windows, you may also need:

```powershell
pip install PyAudio
```

## Project Layout

- `jarvis_ai/main.py`: CLI entrypoint
- `jarvis_ai/assistant.py`: Main agent runtime
- `jarvis_ai/brain.py`: Local contextual brain and follow-up resolution
- `jarvis_ai/llm.py`: LLM provider wrapper
- `jarvis_ai/memory.py`: Short-term and long-term memory
- `jarvis_ai/tools.py`: Tool registry and tool implementations
- `jarvis_ai/voice.py`: Voice input/output helpers
- `jarvis_ai/config.py`: Environment-backed settings
- `jarvis_ai/email_client.py`: Gmail IMAP/SMTP integration
- `jarvis_ai/jarvis_calendar.py`: Google Calendar API integration
- `jarvis_ai/email_calendar_context.py`: Ambient context monitoring
- `jarvis_ai/storage/`: Local persistent data

## Notes

- Shell access is intentionally restricted to a safe allowlist pattern.
- Voice features are optional and degrade gracefully if audio libraries are unavailable.
- Local mode is the default so the assistant can run without any API key.
- You can swap in your preferred model by changing `.env`.
- For tool use (email, calendar), use Ollama or OpenAI backend.