"""Settings. Values come from the .env file next to this app."""
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

if getattr(sys, "frozen", False):  # running as a PyInstaller .exe
    APP_DIR = Path(sys.executable).resolve().parent
else:
    APP_DIR = Path(__file__).resolve().parent

load_dotenv(APP_DIR / ".env")

# Where Dot keeps its private data (Google token, memory database, log)
DATA_DIR = Path(os.getenv("DOT_DATA_DIR") or (Path(os.getenv("APPDATA") or Path.home()) / "DotAssistant"))
DATA_DIR.mkdir(parents=True, exist_ok=True)

CREDENTIALS_FILE = Path(os.getenv("GOOGLE_CREDENTIALS_FILE") or (APP_DIR / "credentials.json"))
TOKEN_FILE = DATA_DIR / "token.json"
DB_FILE = DATA_DIR / "memory.db"
LOG_FILE = DATA_DIR / "dot.log"

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "").strip()
MODEL = os.getenv("DOT_MODEL", "claude-sonnet-5-5")

# Free / alternative brain: any OpenAI-compatible provider (Gemini, Groq, OpenRouter, Ollama...).
# Used when ANTHROPIC_API_KEY is empty and LLM_API_KEY is set.
LLM_API_KEY = os.getenv("LLM_API_KEY", "").strip()
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "https://generativelanguage.googleapis.com/v1beta/openai/").strip()
LLM_MODEL = os.getenv("LLM_MODEL", "gemini-3.8-flash").strip()
PROVIDER = "anthropic" if ANTHROPIC_API_KEY else ("openai" if LLM_API_KEY else "")
HAS_LLM = bool(PROVIDER)

HOTKEY = os.getenv("DOT_HOTKEY", "<ctrl>+<alt>+d")
BRIEF_HOUR = int(os.getenv("DOT_BRIEF_HOUR", "8"))               # morning brief after this hour (0-23)
CHECK_MINUTES = int(os.getenv("DOT_CHECK_MINUTES", "5"))         # how often the background check runs
REMINDER_MINUTES = int(os.getenv("DOT_REMINDER_MINUTES", "15"))  # warn this long before a meeting
