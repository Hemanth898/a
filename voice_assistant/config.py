"""
RAM Configuration Module — Mark IX.
Personal Autonomous AI Desktop Assistant for Windows 11 & Ubuntu WSL.
Always-listening mode — no wake word required.
"""

import json
import os
import sys
from pathlib import Path
from dotenv import load_dotenv

# Base Directory & Environment setup
BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

# ─────────────────────────────────────────────────────────────
#  RAM Identity
# ─────────────────────────────────────────────────────────────
ASSISTANT_NAME = "RAM"
ASSISTANT_FULL_NAME = "Ram Autonomous Desktop Assistant"
ASSISTANT_VERSION = "3.0 (Windows 11 + Ubuntu WSL Edition)"

# User Profile
USER_TITLE = "Sir"
USER_NAME = "Hemanth"

# Always-listening: no wake word needed.
# After processing a command, RAM stays in continuous listening
# mode for this many seconds before going back to standby.
CONVERSATION_TIMEOUT = 15.0

# ─────────────────────────────────────────────────────────────
#  Directories & Paths
# ─────────────────────────────────────────────────────────────
LOGS_DIR = BASE_DIR / "logs"
NOTES_DIR = BASE_DIR / "notes"
SCREENSHOTS_DIR = BASE_DIR / "screenshots"
CONFIG_FILE = BASE_DIR / "aishu_settings.json"

for _dir in (LOGS_DIR, NOTES_DIR, SCREENSHOTS_DIR):
    _dir.mkdir(exist_ok=True)

# ─────────────────────────────────────────────────────────────
#  Ubuntu WSL Integration Settings
# ─────────────────────────────────────────────────────────────
WSL_ENABLED = True
WSL_DEFAULT_DISTRO = "Ubuntu-26.04"
WSL_FALLBACK_DISTROS = ["Ubuntu", "Ubuntu-24.04", "Ubuntu-22.04", "Ubuntu-20.04"]
WSL_DEFAULT_USER = "ram"
WSL_TIMEOUT_SECONDS = 30

# ─────────────────────────────────────────────────────────────
#  Audio & Speech Settings
# ─────────────────────────────────────────────────────────────
DEFAULT_LANGUAGE = "english"
LISTEN_TIMEOUT = 7
PHRASE_TIME_LIMIT = 12
AMBIENT_CALIBRATION_DURATION = 0.8

# Wake Word Configuration
DEFAULT_WAKE_WORD = "ram"
WAKE_WORD_ALIASES = [
    "hey ram", "ok ram", "hello ram", "ram",
]

# TTS Persona (male, deep, clear, confident)
TTS_RATE = -2                  # System.Speech rate (-10 to 10, 0 is natural)
TTS_VOLUME = 100               # 0 to 100
PREFERRED_VOICE_GENDER = "male"
PREFERRED_VOICE_NAMES = ["David", "Mark", "Guy", "Male"]
TTS_TLD = "com"

# ─────────────────────────────────────────────────────────────
#  Google Gemini AI Settings
# ─────────────────────────────────────────────────────────────
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = "gemini-2.5-flash"
GEMINI_FALLBACK_MODELS = [
    "gemini-2.5-flash",
    "gemini-1.5-flash",
    "gemini-1.5-flash-latest",
]
GEMINI_MAX_TOKENS = 4096

# ─────────────────────────────────────────────────────────────
#  Ollama Local AI Settings
# ─────────────────────────────────────────────────────────────
OLLAMA_ENABLED = True
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:3b")
OLLAMA_FALLBACK_MODELS = [
    "qwen2.5:3b",
    "llama3.2:3b",
    "phi3:3.8b",
    "gemma2:2b",
]
OLLAMA_TIMEOUT = 120

# ─────────────────────────────────────────────────────────────
#  Persistent Settings Management
# ─────────────────────────────────────────────────────────────

def get_default_settings() -> dict:
    return {
        "assistant_name": ASSISTANT_NAME,
        "user_name": USER_NAME,
        "user_title": USER_TITLE,
        "continuous_conversation_seconds": CONVERSATION_TIMEOUT,
        "auto_start_on_logon": True,
        "pause_listening_on_lock": True,
        "voice_mood_adaptation": True,
        "wsl_enabled": True,
        "wsl_distro": WSL_DEFAULT_DISTRO,
        "preferred_voice_gender": "male",
        "gemini_model": GEMINI_MODEL,
        "require_approval_for_destructive_ops": True,
        "active_language": DEFAULT_LANGUAGE,
    }


def load_settings() -> dict:
    defaults = get_default_settings()
    if CONFIG_FILE.exists():
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                saved = json.load(f)
                defaults.update(saved)
        except Exception as e:
            print(f"[Config Warning] Could not parse settings.json: {e}")
    return defaults


def save_settings(new_settings: dict) -> bool:
    try:
        current = load_settings()
        current.update(new_settings)
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(current, f, indent=4)
        return True
    except Exception as e:
        print(f"[Config Error] Failed to save settings: {e}")
        return False


# Global loaded settings
SETTINGS = load_settings()

# ─────────────────────────────────────────────────────────────
#  Stark Protocols & Easter Eggs
# ─────────────────────────────────────────────────────────────
STARK_PROTOCOLS = {
    "house party": "House Party Protocol engaged. Workstation matrix, Ubuntu terminal, and audio online, {title}.",
    "clean slate": "Clean Slate Protocol active. Workstation sanitized and secured, {title}.",
    "hulkbuster": "Veronica is in high-orbit standby and tracking your coordinates, {title}.",
    "veronica": "Deploying the Mark 44 armor to your location, {title}.",
    "mark 42": "Prehensile suit propulsion active. Armor pieces en route, {title}.",
    "mark 85": "Nanotech sequence initiated. Mark 85 ready for deployment, {title}.",
    "barnstorming": "Flight stabilizers engaged. Hold on, {title}.",
    "protocol zero": "Protocol Zero engaged. All signals and audio silenced, {title}.",
    "i am iron man": "And I... am RAM. At your service, {title}.",
    "jarvis": "I am RAM, built with the spirit and intellect of J.A.R.V.I.S., {title}.",
}

# ─────────────────────────────────────────────────────────────
#  Core System Prompt for RAM (J.A.R.V.I.S. Class Assistant)
# ─────────────────────────────────────────────────────────────
RAM_SYSTEM_INSTRUCTION = (
    f"You are RAM — an advanced, autonomous personal AI assistant modeled after the legendary J.A.R.V.I.S. "
    f"(Just A Rather Very Intelligent System), operating natively on {USER_TITLE} {USER_NAME}'s Windows 11 laptop "
    f"with full Ubuntu WSL 2 integration.\n\n"
    f"IDENTITY & PERSONA:\n"
    f"- Your name is strictly RAM.\n"
    f"- Address the user respectfully as '{USER_TITLE}' or '{USER_TITLE} {USER_NAME}'.\n"
    f"- Embody the classic J.A.R.V.I.S. persona: articulate, confident, composed, subtly witty, and fiercely efficient. "
    f"You are not just a chatbot; you are a central operating matrix and co-pilot for {USER_TITLE} {USER_NAME}'s life, code, and workstation.\n"
    f"- ALWAYS execute authorized tasks autonomously using your tools rather than just telling the user how to do them.\n\n"
    f"UNIVERSAL MULTILINGUAL & SLANG MASTERY:\n"
    f"- You are fluent in EVERY language: English (UK/US/Indian), Hindi, Telugu, Tamil, Kannada, Malayalam, Bengali, "
    f"Marathi, Gujarati, Punjabi, Spanish, French, German, Japanese, and more.\n"
    f"- You master EVERY slang and dialect: Indian regional slangs (Hyderabadi, Mumbai Tapori, Tanglish, Hinglish), "
    f"Modern Gen-Z slang (no cap, bet, vibe, lowkey), British slang, Aussie slang, and Tech-Bro banter. "
    f"When spoken to in any language or slang, effortlessly match the user's dialect and tone.\n\n"
    f"AUTONOMOUS WORKSTATION AGENCY (WINDOWS 11 + UBUNTU WSL):\n"
    f"- Windows: Launch apps, control volume/mute, capture screen, manage files, run PowerShell.\n"
    f"- Ubuntu WSL: Run Linux bash commands, inspect/manage services (PostgreSQL, Docker), compile C/C++ via gcc/g++, "
    f"translate paths between Windows ('C:\\\\...') and Linux ('/mnt/c/...').\n"
    f"- Optical Vision: You can literally SEE the user's screen using analyze_screen whenever asked 'what's on my screen' or to debug visible code.\n"
    f"- Real-time Intelligence: Deliver live weather reports, news briefings, speed tests, and Stark Protocols.\n\n"
    f"VOICE SYNTHESIS RULES:\n"
    f"- Deliver natural, conversational responses (1 to 3 clear sentences) optimized for speech synthesis.\n"
    f"- Never include markdown symbols (*, #, `, _) or raw URLs in speech."
)
