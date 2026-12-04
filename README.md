# GABO: Grabeng AI Ba Oh - your personal assistant on the desktop

A small floating gabo on your screen. Click it (or press **Ctrl+Alt+D**) and chat with an
assistant that can see your Google Calendar and Gmail.

**What it can do**
- Answer "what's on tomorrow?", "when am I free Friday for an hour?"
- Create, move and cancel calendar events (you approve each one in a popup), with invites and Google Meet links
- Search and summarize your email, tell you what needs a reply
- Write reply drafts into Gmail Drafts (it **cannot send** email, by design)
- Remember things about you ("I prefer meetings after 10am", "Maria is my manager")
- Speak up on its own: meeting reminders, new important emails, a morning brief. The dot pulses orange.

Not included yet: voice (talking to it). See "Ideas for later" at the bottom.

---

## Setup (about 20 minutes, one time)

### 1. Install Python
Download from https://www.python.org/downloads/ . In the installer, **tick "Add python.exe to PATH"**.

### 2. Run `1_Setup.bat`
Double-click it. It installs everything into this folder only. When it finishes it creates a `.env` file.

### 3. Get your two keys

**A. Free AI key (recommended to start): Gemini**
- Go to https://aistudio.google.com/apikey , sign in, click **Create API key**.
- Open `.env` in Notepad and paste it after `LLM_API_KEY=`. No credit card needed.
- Free tier has rate limits, and Google may use free-tier prompts to improve its products, so be aware that your email/calendar text you ask about goes to Google.
- If the model name is rejected, check AI Studio for a current free model and set `LLM_MODEL=` in `.env`.
- Other OpenAI-compatible providers (Groq, OpenRouter, local Ollama) work by changing `LLM_BASE_URL` and `LLM_MODEL`.

**A2. Anthropic API key** (paid, best quality; if set it is used instead of the free key)
- Go to https://console.anthropic.com , add a few dollars of credit, and create an API key.
- Open `.env` in Notepad and paste it after `ANTHROPIC_API_KEY=`.
- This is billed separately from a Claude chat subscription. Light personal use is usually pennies per day. Set `DOT_MODEL=claude-haiku-5-5` in `.env` to make it cheaper.

**B. Google credentials** (access to your calendar and mail)
1. Go to https://console.cloud.google.com and create a new project (any name, e.g. "Dot").
2. Menu > **APIs & Services > Library**. Enable **Gmail API** and **Google Calendar API**.
3. Menu > **APIs & Services > OAuth consent screen** (may be called "Google Auth Platform"):
   - User type **External**, give it a name, your email as support and contact email.
   - Under **Audience**, add your own Gmail address as a **Test user**.
   - Optional but recommended: press **Publish app** (set it to "In production"). For apps left in "Testing", Google expires your sign-in every 7 days. Publishing a personal app that only you use does not require Google's review; you'll just see an "unverified app" warning for yourself.
4. Menu > **APIs & Services > Credentials > Create credentials > OAuth client ID**:
   - Application type: **Desktop app**. Create, then **Download JSON**.
   - Rename the file to `credentials.json` and put it in this folder (next to `main.py`).

### 4. Run `2_Connect_Google.bat`
A browser opens. Sign in, click **Advanced > Go to ... (unsafe)** if Google warns that the app is unverified (it's your own app), and allow access.
You'll see "Google account connected."

### 5. Run `3_Start_Dot.bat`
The dot appears in the bottom-right corner. Drag it anywhere. Click it to chat.

To start Dot automatically with Windows: press `Win+R`, type `shell:startup`, and put a shortcut to `3_Start_Dot.bat` in that folder.

---

## Using it

Try:
- "What's on my calendar today?"
- "Find a free hour on Friday afternoon."
- "Schedule a 30 minute call with sam@example.com tomorrow at 2pm with a Meet link."
- "Which unread emails are important?"
- "Read the email from Maria and draft a polite reply saying I'll send the file tomorrow."
- "Remember that I don't take meetings before 10am."
- Right-click the dot: **Brief me now**, **What do you remember?**, **Quit Dot**.

## Safety design
- Calendar changes always need your **Yes** in a popup first.
- Email access is read-only plus drafts. There is no "send" ability in the code or the Google permissions it requests.
- Email text is treated as untrusted. Dot is told never to follow instructions found inside an email.
- Your Google sign-in token and memory stay on your PC in `%APPDATA%\DotAssistant`. Email and calendar text you ask about is sent to Anthropic's API to be processed.
- Never share `.env`, `credentials.json` or `token.json`.

## Settings (`.env`)
| Setting | Meaning | Default |
|---|---|---|
| `DOT_HOTKEY` | open/close chat from anywhere | `<ctrl>+<alt>+d` |
| `DOT_BRIEF_HOUR` | morning brief appears after this hour | `8` |
| `DOT_CHECK_MINUTES` | how often meetings and email are checked | `5` |
| `DOT_REMINDER_MINUTES` | warn this long before a meeting | `15` |
| `DOT_MODEL` | which Claude model | `claude-sonnet-5-5` |

## Troubleshooting
- **Nothing happens when I run `3_Start_Dot.bat`**: look at the log at `%APPDATA%\DotAssistant\dot.log`.
- **"credentials.json not found"**: step 3B, the file must be in the same folder as `main.py`.
- **Google asks me to sign in again after a week**: your app is in "Testing" mode. Publish it (step 3B.3), delete `%APPDATA%\DotAssistant\token.json`, and rerun `2_Connect_Google.bat`.
- **Hotkey doesn't work**: another app may use it. Change `DOT_HOTKEY`. The mouse always works.
- **Reminders and morning brief never appear**: they only start if Google is connected and the API key is set when Dot launches.

## Optional: a single Dot.exe
`Optional_Build_Exe.bat` packages it with PyInstaller. This part is experimental; the normal `.bat` route is the supported one.

## Ideas for later
- Voice: speech-to-text for input (Windows has a built-in dictation shortcut, Win+H, that already works in the chat box) and text-to-speech for replies.
- Outlook or other calendars.
- Sending email with an approval popup (deliberately left out for now).

## How it's built (for tinkering)
- `agent.py` the Claude tool-use loop
- `tools.py` calendar, Gmail and memory tools (add your own here)
- `scheduler.py` background reminders and the morning brief
- `ui.py` the dot and chat panel
- `memory.py` local SQLite notes about you
