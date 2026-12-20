# RAM — Autonomous Personal AI Desktop Assistant (J.A.R.V.I.S. Mark X)

> **"I am RAM, built with the spirit and intellect of J.A.R.V.I.S."**

A fully autonomous, always-listening personal AI assistant for Windows 11 with deep Ubuntu WSL 2 integration. Inspired by J.A.R.V.I.S. from Iron Man, RAM provides complete desktop agency through voice commands, system automation, and intelligent conversation.

## 🎯 Core Philosophy

- **Local-First Privacy**: Ollama runs entirely on your machine — no data leaves your system
- **Cloud Fallback**: Google Gemini provides advanced tool calling when needed
- **Always Listening**: No wake word required — just speak naturally
- **Adaptive Voice Tone**: Locally estimates soft or high-energy vocal delivery and gently adjusts response style
- **Full Desktop Agency**: Control Windows, WSL, files, apps, and system settings autonomously
- **Multilingual**: Fluent in 50+ languages and regional dialects/slangs

## ✨ Capabilities

### 🧠 AI Intelligence
- **Primary**: Ollama (local, private) — qwen2.5, llama3.2, phi3, gemma2, mistral
- **Fallback**: Google Gemini 2.5 Flash with full function/tool calling
- **Persistent Memory**: SQLite-based long-term memory across sessions
- **Language Detection**: Auto-detects 50+ languages and 8+ slang dialects

### 🖥️ Windows 11 Control
- Launch/close any application (VS Code, Chrome, Terminal, etc.)
- System controls: volume, brightness, mute, lock, sleep, shutdown
- Window management: snap, maximize, minimize, switch
- Process management: list, kill, monitor resources
- Clipboard history & management
- Desktop notifications
- PowerShell script execution

### 🐧 Ubuntu WSL 2 Integration
- Native Linux command execution
- C/C++ compilation with GCC/G++
- Python script execution in WSL
- Git repository management
- Service control (Docker, PostgreSQL, nginx, etc.)
- Path translation (Windows ↔ WSL)
- Interactive terminal launching

### 📡 Real-Time Intelligence
- Weather reports (global locations)
- News briefings (Google News RSS)
- Internet speed tests
- Network connectivity & public IP
- System diagnostics (CPU, RAM, Disk, Battery, GPU)
- Screen vision analysis (what's on your screen)

### 🎭 J.A.R.V.I.S. Protocols
- **House Party**: Launch dev environment (VS Code, WSL, GitHub, lo-fi)
- **Clean Slate**: Lock workstation, clear clipboard, minimize windows
- **Full Diagnostic**: Complete system telemetry report
- **Protocol Zero**: Mute audio, minimize all windows
- **Daily Briefing**: Time, weather, system status, news

### 🌍 Multilingual Support
- **50+ Languages**: English (US/UK/IN), Hindi, Telugu, Tamil, Kannada, Malayalam, Bengali, Marathi, Gujarati, Punjabi, Spanish, French, German, Japanese, Korean, Chinese, Arabic, Russian, Portuguese, Italian, Dutch, and more
- **8+ Slang Dialects**: Mumbai Tapori, Telugu Mass, Tamil Colloquial, Gen-Z, British, American Urban, Hinglish
- **Auto-accent switching**: Indian, British, American, Australian, Canadian, Irish, South African, NZ

## 🚀 Quick Start

### Prerequisites
1. **Windows 11** with **WSL 2** enabled
2. **Ubuntu 22.04/24.04/26.04** installed in WSL
3. **Ollama** installed and running
4. **Python 3.10+** with pip

### Installation

```powershell
# 1. Clone or navigate to the project
cd D:\voice_assistant

# 2. Install Python dependencies
pip install -r requirements.txt

# 3. Install Ollama (if not already)
# Download from: https://ollama.ai/download

# 4. Pull a model (qwen2.5:3b recommended for speed/capability balance)
ollama pull qwen2.5:3b

# 5. Start Ollama server (keep running in background)
ollama serve

# 6. Configure environment
copy .env.example .env
# Edit .env and add your GEMINI_API_KEY (optional but recommended for tool calling)

# 7. Run RAM
python main.py
```

### Optional: Gemini API Key (for cloud fallback & tool calling)
1. Get API key: https://makersuite.google.com/app/apikey
2. Add to `.env`:
   ```env
   GEMINI_API_KEY=your_actual_key_here
   ```

## 🎮 Usage

### Voice Commands (Always Listening)
Just speak naturally — no wake word needed:

```
"Hey Ram, what's the weather in Hyderabad?"
"Open VS Code and launch Ubuntu terminal"
"Run a speed test"
"Take a screenshot"
"Lock my workstation"
"Set a timer for 10 minutes"
"Remind me to call mom in 30 minutes"
"What's on my screen?"
"Compile and run my C++ code"
"Git status in my project folder"
"Switch language to Hindi"
"Play lo-fi hip hop on YouTube"
"Give me a system diagnostic"
"Execute House Party Protocol"
```

### Command Line Options
```powershell
python main.py              # Start normally (background + tray)
python main.py --gui        # Start with dashboard visible
python main.py --check      # Verify dependencies
python main.py --status     # Show system/AI status
python main.py --stop       # Stop running instance
python main.py --setup-startup    # Enable auto-start on Windows logon
python main.py --remove-startup   # Disable auto-start
```

### System Tray
Right-click the RAM tray icon (🔵) for:
- Open Dashboard
- Trigger Voice Command
- Pause/Resume Listening
- Check WSL Status
- View Activity Logs
- Exit RAM

### Desktop Dashboard
Press `--gui` or click "Open Dashboard" in tray for:
- Live conversation log
- Text command input
- Voice trigger button
- System telemetry (CPU, RAM, WSL)
- WSL terminal launcher

## ⚙️ Configuration

### Environment Variables (`.env`)
```env
# Required for cloud AI fallback & vision
GEMINI_API_KEY=your_key_here

# Ollama settings
OLLAMA_HOST=http://localhost:11434
OLLAMA_MODEL=qwen2.5:3b

# Identity
ASSISTANT_NAME=RAM
USER_NAME=Hemanth
USER_TITLE=Sir

# WSL
WSL_DEFAULT_DISTRO=Ubuntu-26.04
```

### Settings File (`aishu_settings.json`)
Auto-managed through the dashboard or voice commands:
- Assistant name, user name/title
- Auto-start on logon
- Pause listening on lock
- `voice_mood_adaptation`: enable/disable local vocal-delivery adaptation (enabled by default)
- Preferred language/accent
- Gemini model selection

Voice adaptation uses only coarse microphone energy and speaking-rate cues; it is
not a reliable emotion detector and does not store audio features. RAM avoids
claiming to know how you feel, and uses its normal tone when cues are ambiguous.

## 🛠️ Development

### Project Structure
```
voice_assistant/
├── main.py              # Entry point, CLI args, dependency checks
├── core_engine.py       # Background orchestrator, voice loop, tray/session integration
├── config.py            # All configuration, constants, Stark protocols
├── ai_brain.py          # Cognitive core (Ollama → Gemini fallback with tools)
├── ollama_client.py     # Local Ollama HTTP client
├── commands.py          # 100+ voice command handlers (local fast-path)
├── aishu_tools.py       # Autonomous tools for AI function calling
├── speech_listener.py   # Speech recognition, wake word, chimes
├── voice_mood.py        # Local vocal-delivery cue estimation
├── tts_engine.py        # Multi-backend TTS (SAPI, PowerShell, gTTS)
├── tray_app.py          # Windows system tray UI
├── session_watcher.py   # Windows lock/unlock detection
├── security_manager.py  # Command approval, logging, credential redaction
├── memory_store.py      # SQLite persistent memory
├── languages.py         # 50+ languages, 8+ slang dialects, detection
├── wsl_bridge.py        # WSL command execution, path translation
├── startup_manager.py   # Windows startup registration
├── aishu_gui.py         # Tkinter desktop dashboard
├── requirements.txt     # Python dependencies
├── .env.example         # Environment template
└── logs/                # Activity, command, error, WSL logs
```

### Adding New Tools
1. Add function to `aishu_tools.py`
2. Register in `RAM_TOOLS` list
3. Function will be available to Gemini for autonomous execution

### Adding Voice Commands
1. Add handler function to `commands.py`
2. Add dispatch logic in `execute_command()`
3. Commands are tried before AI fallback

## 🔧 Troubleshooting

### Ollama Not Connecting
```powershell
# Check Ollama is running
ollama serve

# Verify model installed
ollama list

# Test API
curl http://localhost:11434/api/tags
```

### Microphone Not Working
- Windows Settings → Privacy → Microphone → Allow apps to access
- Run `python test_mic.py` to test
- Check `speech_recognition` can list devices

### TTS Not Speaking
- Ensure Windows Speech Platform installed
- Check `pywin32` installed: `pip install pywin32`
- Run `python -c "import win32com.client; win32com.client.Dispatch('SAPI.SpVoice').Speak('test')"`

### WSL Commands Fail
- Verify distro name: `wsl -l -v`
- Check default distro: `wsl -l -q`
- Test manually: `wsl -d Ubuntu-26.04 -e bash -c "echo hello"`

### Import Errors
```powershell
pip install -r requirements.txt
# For pywin32 specifically:
pip install pywin32
python -m pip install --upgrade pip setuptools wheel
```

## 📜 License

MIT License — Build your own J.A.R.V.I.S.

## 🙏 Acknowledgments

- Inspired by J.A.R.V.I.S. from Marvel's Iron Man
- Ollama team for local AI infrastructure
- Google for Gemini API
- Open source community for all the libraries

---

**"All systems operational. RAM online and ready, Sir. I'm listening."** 🤖