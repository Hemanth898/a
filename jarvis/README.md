# JARVIS - Advanced AI Assistant

A fully functional, local-first AI assistant with voice control, home automation, productivity tools, and system control. Built for privacy and extensibility.

## Features

- **Voice Interface**: Wake word → VAD → STT → TTS pipeline
- **Local LLM**: Runs on your hardware (RTX 3050 12GB VRAM tested)
- **Plugin Architecture**: Modular capabilities
- **Memory System**: Short-term, long-term (vector), episodic
- **Proactive Intelligence**: Pattern learning, autonomous actions

## Capabilities (Plugins)

| Plugin | Capabilities |
|--------|-------------|
| **Home Assistant** | Lights, climate, locks, scenes, automations |
| **Calendar** | CalDAV events, scheduling, free slots |
| **Email** | IMAP/SMTP read, send, search |
| **Filesystem** | Read/write/search/watch files |
| **Web Search** | SearXNG/DuckDuckGo/Brave search |
| **Code Executor** | Sandboxed Python execution |
| **System Control** | Apps, media, volume, power, processes |
| **Screen Vision** | Screen capture, OCR, template matching |

## Hardware Requirements

| Component | Minimum | Recommended |
|-----------|---------|-------------|
| GPU | RTX 3050 8GB | RTX 3090/4090 24GB |
| VRAM | 8GB | 24GB |
| RAM | 16GB | 32GB+ |
| Storage | 20GB SSD | 50GB NVMe |

**Tested on**: Lenovo LOQ RTX 3050 12GB VRAM, 12GB RAM

## Quick Start

### 1. Clone and Setup

```bash
cd jarvis
python scripts/setup.py
```

### 2. Configure

```bash
cp .env.example .env
# Edit .env with your keys
# Edit config/settings.yaml for detailed config
```

### 3. Install Ollama (LLM Backend)

```bash
# Windows: Download from https://ollama.ai
# Linux/macOS: curl -fsSL https://ollama.ai/install.sh | sh

ollama serve
ollama pull llama3:8b-instruct-q4_K_M
```

### 4. Run JARVIS

```bash
python scripts/run.py
```

Say **"Jarvis"** to activate.

## Configuration

Main config: `config/settings.yaml`

Key sections:
- `voice`: Wake word, STT, TTS settings
- `llm`: Model, temperature, function calling
- `memory`: Vector DB, retention
- `plugins`: Enable/disable capabilities
- `home_assistant`: HA connection
- `calendar/email`: Credentials
- `proactive`: Autonomous behaviors

## Voice Pipeline

```
Microphone → Wake Word (Porcupine) → VAD (Silero) → STT (Whisper.cpp) → LLM → TTS (Piper) → Speakers
```

Latency target: <2s end-to-end on RTX 3050

## Plugin Development

Create `plugins/custom/my_plugin.py`:

```python
from core.plugin import BasePlugin, PluginManifest

class MyPlugin(BasePlugin):
    def _create_manifest(self) -> PluginManifest:
        return PluginManifest(
            name="my_plugin",
            version="1.0.0",
            description="My custom capability",
            provides=["my_plugin.do_something"]
        )
    
    async def initialize(self):
        return True
    
    async def shutdown(self):
        pass
    
    @BasePlugin.provides("my_plugin.do_something", "Description")
    async def do_something(self, param: str) -> dict:
        return {"result": f"Did {param}"}
```

Add to `config/settings.yaml`:
```yaml
plugins:
  enabled:
    - "my_plugin"
```

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                      JARVIS CORE                            │
├─────────────────────────────────────────────────────────────┤
│  Config  │  Event Bus  │  Plugin Manager  │  Capability Reg │
├─────────────────────────────────────────────────────────────┤
│  Memory Manager (Short/Long/Episodic)  │  LLM Agent        │
├─────────────────────────────────────────────────────────────┤
│  Voice Pipeline (Wake→VAD→STT→TTS)                          │
├─────────────────────────────────────────────────────────────┤
│  Plugins: HA | Calendar | Email | FS | Web | Code | Sys | Vision │
└─────────────────────────────────────────────────────────────┘
```

## Commands Examples

**Home**: "Turn on living room lights", "Set thermostat to 72", "Lock front door"

**Productivity**: "Create meeting tomorrow 2pm", "Read unread emails", "Search for Python async tutorial"

**System**: "Open VS Code", "Volume 50", "Play music", "What's using CPU?"

**Code**: "Run script analyze.py", "Calculate fibonacci 100", "Install requests package"

**Vision**: "What's on my screen?", "Find text 'error' on screen", "Click the submit button"

## Privacy

- **100% Local**: No cloud required (except optional web search)
- **No Telemetry**: Zero data collection
- **Your Data**: Stays on your machine
- **Open Source**: Full transparency

## Troubleshooting

**Wake word not working**:
- Check `PORCUPINE_ACCESS_KEY` in .env
- Verify microphone permissions
- Try `openwakeword` alternative

**LLM slow**:
- Use smaller model: `llama3:8b-instruct-q4_K_M`
- Enable GPU offload: `n_gpu_layers=-1` in llama.cpp
- Try vLLM for better throughput

**Audio issues**:
- Install PortAudio: `sudo apt install portaudio19-dev` (Linux)
- Check default input/output devices

**Home Assistant not connecting**:
- Verify URL and long-lived token
- Check firewall/network

## Roadmap

- [ ] Multi-user voice profiles
- [ ] Mobile app companion
- [ ] LLaVA integration for vision
- [ ] RAG over personal documents
- [ ] Plugin marketplace
- [ ] Web UI dashboard

## License

MIT License - Build your own JARVIS.

---

*"Sometimes you gotta run before you can walk."* — Tony Stark