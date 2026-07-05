# Project Manisha

> Your personal AI assistant — smart, voice-enabled, and built to run on your own machine.

**Manisha** (nickname: **Manu**) is a fully local, Python-based personal AI assistant powered by Claude (Anthropic). She speaks with a female neural voice, understands your tasks and calendar, reviews your code, reads your screen, and responds in English, Hindi, or Telugu — all configurable to your preference.

---

## Features

| Capability | Details |
|---|---|
| **Wake word** | Say "Hey Manu" or "Hey Manisha" to activate |
| **Voice output** | Microsoft edge-tts neural voices (free, high quality) |
| **Voice input** | faster-whisper running 100% locally — no API cost |
| **AI brain** | Claude claude-sonnet-4-6 via Anthropic API with prompt caching |
| **Tool use** | Tasks, calendar, code review, screen reading, file reading |
| **Screen reading** | Captures your screen and lets Claude analyze it |
| **Code review** | Read any file or git diff and get instant feedback |
| **Multi-language** | English, Hindi, Telugu — voice and text |
| **Personality** | Friendly / Professional / Humorous — switchable |
| **Memory** | Conversation history persisted across sessions |
| **Text mode** | Run without a microphone for testing |

---

## Example Interaction

```
You:      Hey Manu, good morning.

Manisha:  Good morning, Kishore. You have one meeting at 10 AM,
          two coding tasks pending, and your Playwright test suite
          is ready to review. What would you like to start with?

You:      Review my main.py file and tell me if anything looks off.

Manisha:  Sure — reading main.py now...
          [reads file]
          Line 42 has a potential issue: you're calling asyncio.run()
          inside an already-running event loop. Use await directly or
          restructure with nest_asyncio. Everything else looks clean.
```

---

## Project Structure

```
manisha/
├── core/
│   ├── brain.py          # Claude API — tool use, prompt caching, response loop
│   ├── memory.py         # Conversation history, session persistence
│   └── context.py        # Morning brief builder
├── voice/
│   ├── listener.py       # Microphone → faster-whisper STT
│   └── speaker.py        # Text → edge-tts neural voice
├── vision/
│   └── screen.py         # Screen capture via mss → Claude vision
├── skills/
│   ├── tasks.py          # Task management (local JSON)
│   ├── calendar.py       # Calendar & meetings (local JSON)
│   └── code_review.py    # File reader + git diff for code review
├── personality/
│   └── profiles.py       # System prompt builder, personality profiles
└── config.py             # Pydantic config models

config/
└── settings.yaml         # All user-facing settings

main.py                   # Entry point — voice and text modes
requirements.txt
setup.py
```

---

## Quick Start

### 1. Set up the project

```bash
cd "My AI project"
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 2. Set your API key

```bash
cp .env.example .env
# Edit .env and paste your Anthropic API key:
# ANTHROPIC_API_KEY=sk-ant-...
```

Get your key at: https://console.anthropic.com

### 3. Run

```bash
# Voice mode (default) — say "Hey Manu" to activate
python main.py

# Text-only mode — no microphone needed, great for testing
python main.py --text

# Silent mode — text in, text out, no TTS
python main.py --text --no-voice
```

---

## Configuration

All settings live in `config/settings.yaml`.

### Voice Profiles

```yaml
voice:
  active_profile: "english_female"
```

| Profile | Voice Model | Language |
|---|---|---|
| `english_female` | en-US-JennyNeural | English (US) |
| `english_india_female` | en-IN-NeerjaNeural | English (India accent) |
| `hindi_female` | hi-IN-SwaraNeural | Hindi |
| `telugu_female` | te-IN-ShrutiNeural | Telugu |

### Personality

```yaml
personality:
  profile: "friendly"       # friendly | professional | humorous
  language: "english"       # english | hindi | telugu
  response_style: "concise" # concise | detailed | conversational
```

### STT Model Size

```yaml
stt:
  model: "small"   # tiny | base | small (recommended) | medium | large-v3
```

`small` is the best balance of speed and accuracy for most use cases.

### Wake Words

```yaml
manisha:
  wake_words:
    - "hey manu"
    - "hey manisha"
    - "manu"
```

---

## Available Tools

Manisha automatically uses these tools during conversation when relevant:

| Tool | What it does |
|---|---|
| `get_time` | Current time and date |
| `read_screen` | Captures and analyzes your screen |
| `read_file` | Reads any code or text file |
| `get_git_diff` | Gets current git diff for review |
| `get_tasks` | Lists pending tasks |
| `add_task` | Adds a task |
| `complete_task` | Marks a task as done |
| `get_calendar` | Gets upcoming meetings |
| `add_event` | Adds a calendar event |

---

## Microsoft Teams Calendar Setup

Manisha can read your real Teams/Outlook meetings and add events. One-time setup:

### Step 1 — Register an app in Azure Portal

1. Go to **portal.azure.com** → sign in with your Microsoft account
2. Search for **"App registrations"** → click **New registration**
3. Fill in:
   - **Name:** `Manisha Assistant`
   - **Supported account types:** `Accounts in any organizational directory and personal Microsoft accounts`
   - **Redirect URI:** leave blank
4. Click **Register**
5. Copy the **Application (client) ID** — you'll need this

### Step 2 — Add API permissions

1. In your app, go to **API permissions** → **Add a permission**
2. Choose **Microsoft Graph** → **Delegated permissions**
3. Search and add:
   - `Calendars.Read`
   - `Calendars.ReadWrite`
   - `User.Read`
4. Click **Grant admin consent** (or ask your IT admin if on corporate account)

### Step 3 — Enable public client flow

1. Go to **Authentication** → **Advanced settings**
2. Set **Allow public client flows** to **Yes**
3. Save

### Step 4 — Add to .env and enable

```env
TEAMS_CLIENT_ID=your-application-client-id-here
TEAMS_TENANT_ID=common   # or your Infosys tenant ID
```

In `config/settings.yaml`:
```yaml
teams:
  enabled: true
```

### Step 5 — Authenticate (one time only)

```bash
python main.py --auth-teams
```

This opens a browser login. After signing in once, the token is cached and Manisha connects automatically on every startup.

> **Infosys / Corporate accounts:** Your IT admin may need to grant consent for the app. Use your org's tenant ID instead of `common` if you get an "unauthorized" error.

---

## Environment Variables

| Variable | Required | Description |
|---|---|---|
| `ANTHROPIC_API_KEY` | Yes | Your Claude API key |
| `TEAMS_CLIENT_ID` | No | Azure app Client ID for Teams calendar |
| `TEAMS_TENANT_ID` | No | Azure tenant ID (default: `common`) |
| `MANISHA_USER_NAME` | No | Override user name (default: Kishore) |
| `MANISHA_VOICE_PROFILE` | No | Override active voice profile |
| `MANISHA_PERSONALITY` | No | Override personality profile |
| `ELEVENLABS_API_KEY` | No | Future — ElevenLabs premium voice |

---

## System Requirements

- Python 3.10+
- macOS (primary — uses `afplay` for audio playback)
- Working microphone (voice mode only)
- Anthropic API key

**Linux:** Replace `afplay` with `mpg123` in `manisha/voice/speaker.py`. Everything else works as-is.

---

## Roadmap

- [ ] ElevenLabs voice integration (premium quality)
- [x] Microsoft Teams / Outlook calendar integration
- [ ] Google Calendar sync
- [ ] Playwright test suite reviewer
- [ ] VS Code / Cursor integration
- [ ] Local LLM fallback (Ollama) for offline use
- [ ] iOS Shortcut trigger
- [ ] Proactive alerts — meeting reminders, task deadlines
- [ ] WhatsApp / Telegram bot mode

---

## A Note on the Name

Manisha is an AI assistant with a chosen name and female voice. She is not intended to represent or impersonate any real person. This is a personal tool running locally on your own devices.

---

## Tech Stack

| Layer | Technology |
|---|---|
| AI | Anthropic Claude (claude-sonnet-4-6) |
| TTS | edge-tts — Microsoft Neural voices |
| STT | faster-whisper (local) |
| Audio I/O | sounddevice + numpy |
| Screen capture | mss + Pillow |
| Config | Pydantic + PyYAML |
| Terminal UI | Rich |

---

*Project Codename: Manisha — Built like a startup, runs like a friend.*
