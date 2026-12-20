"""Configuration management for JARVIS."""
from __future__ import annotations
import yaml
from pathlib import Path
from typing import Any, Dict, Optional
from dataclasses import dataclass, field
import os
from dotenv import load_dotenv

# Load .env file if it exists
load_dotenv()


@dataclass
class SystemConfig:
    name: str = "JARVIS"
    version: str = "0.1.0"
    log_level: str = "INFO"
    data_dir: str = "data"


@dataclass
class WakeWordConfig:
    engine: str = "porcupine"
    access_key: str = ""
    keywords: list = field(default_factory=lambda: ["jarvis", "hey jarvis"])
    sensitivity: float = 0.6


@dataclass
class VADConfig:
    engine: str = "silero"
    threshold: float = 0.5
    min_silence_ms: int = 800
    min_speech_ms: int = 200


@dataclass
class STTConfig:
    engine: str = "faster_whisper"
    model: str = "base.en"
    language: str = "en"
    beam_size: int = 5
    temperature: float = 0.0
    device: str = "cuda"
    compute_type: str = "float16"


@dataclass
class TTSConfig:
    engine: str = "piper"
    model: str = "en_US-lessac-medium"
    speed: float = 1.0
    sample_rate: int = 22050


@dataclass
class VoiceConfig:
    wake_word: WakeWordConfig = field(default_factory=WakeWordConfig)
    vad: VADConfig = field(default_factory=VADConfig)
    stt: STTConfig = field(default_factory=STTConfig)
    tts: TTSConfig = field(default_factory=TTSConfig)


@dataclass
class LLMConfig:
    engine: str = "ollama"
    base_url: str = "http://localhost:11434"
    model: str = "llama3:8b-instruct-q4_K_M"
    context_window: int = 8192
    max_tokens: int = 2048
    temperature: float = 0.3
    top_p: float = 0.9
    function_calling: bool = True
    system_prompt: str = ""


@dataclass
class ShortTermMemoryConfig:
    max_messages: int = 20
    max_tokens: int = 4000


@dataclass
class LongTermMemoryConfig:
    engine: str = "chromadb"
    path: str = "data/chroma"
    collection: str = "jarvis_memory"
    embedding_model: str = "nomic-embed-text"
    max_results: int = 5


@dataclass
class EpisodicMemoryConfig:
    enabled: bool = True
    path: str = "data/episodic.jsonl"


@dataclass
class MemoryConfig:
    short_term: ShortTermMemoryConfig = field(default_factory=ShortTermMemoryConfig)
    long_term: LongTermMemoryConfig = field(default_factory=LongTermMemoryConfig)
    episodic: EpisodicMemoryConfig = field(default_factory=EpisodicMemoryConfig)


@dataclass
class PluginsConfig:
    auto_load: bool = True
    directories: list = field(default_factory=lambda: ["plugins/builtin", "plugins/custom"])
    enabled: list = field(default_factory=list)


@dataclass
class HomeAssistantConfig:
    url: str = "http://homeassistant.local:8123"
    token: str = ""
    auto_discover: bool = True


@dataclass
class CalendarConfig:
    provider: str = "caldav"
    url: str = ""
    username: str = ""
    password: str = ""


@dataclass
class EmailConfig:
    provider: str = "imap"
    imap_server: str = ""
    imap_port: int = 993
    smtp_server: str = ""
    smtp_port: int = 587
    username: str = ""
    password: str = ""


@dataclass
class WebSearchConfig:
    engine: str = "searxng"
    url: str = "http://localhost:8080"
    api_key: str = ""


@dataclass
class CodeExecutorConfig:
    sandbox: bool = True
    timeout_seconds: int = 30
    allowed_imports: list = field(default_factory=lambda: [
        "os", "sys", "json", "requests", "datetime", "pathlib", "numpy", "pandas"
    ])
    working_dir: str = "data/code"


@dataclass
class ScreenCaptureConfig:
    enabled: bool = True
    interval_seconds: int = 2


@dataclass
class CameraConfig:
    enabled: bool = False
    device_id: int = 0


@dataclass
class VisionConfig:
    screen_capture: ScreenCaptureConfig = field(default_factory=ScreenCaptureConfig)
    camera: CameraConfig = field(default_factory=CameraConfig)


@dataclass
class ProactiveConfig:
    enabled: bool = True
    suggestion_interval_minutes: int = 15
    pattern_learning: bool = True
    autonomous_actions: list = field(default_factory=lambda: [
        "lights_sunset", "meeting_prep", "break_reminders"
    ])


@dataclass
class Settings:
    system: SystemConfig = field(default_factory=SystemConfig)
    voice: VoiceConfig = field(default_factory=VoiceConfig)
    llm: LLMConfig = field(default_factory=LLMConfig)
    memory: MemoryConfig = field(default_factory=MemoryConfig)
    plugins: PluginsConfig = field(default_factory=PluginsConfig)
    home_assistant: HomeAssistantConfig = field(default_factory=HomeAssistantConfig)
    calendar: CalendarConfig = field(default_factory=CalendarConfig)
    email: EmailConfig = field(default_factory=EmailConfig)
    web_search: WebSearchConfig = field(default_factory=WebSearchConfig)
    code_executor: CodeExecutorConfig = field(default_factory=CodeExecutorConfig)
    vision: VisionConfig = field(default_factory=VisionConfig)
    proactive: ProactiveConfig = field(default_factory=ProactiveConfig)

    @classmethod
    def load(cls, path: str | Path = "config/settings.yaml") -> "Settings":
        path = Path(path)
        if not path.exists():
            raise FileNotFoundError(f"Config not found: {path}")
        
        with open(path, "r") as f:
            data = yaml.safe_load(f) or {}
        
        # Override with environment variables
        data = cls._apply_env_overrides(data)
        
        return cls._from_dict(data)
    
    @classmethod
    def _apply_env_overrides(cls, data: Dict[str, Any]) -> Dict[str, Any]:
        """Apply environment variable overrides to config."""
        # Voice wake word
        if os.getenv("PORCUPINE_ACCESS_KEY"):
            data.setdefault("voice", {}).setdefault("wake_word", {})["access_key"] = os.getenv("PORCUPINE_ACCESS_KEY")
        
        # Home Assistant
        if os.getenv("HOME_ASSISTANT_URL"):
            data.setdefault("home_assistant", {})["url"] = os.getenv("HOME_ASSISTANT_URL")
        if os.getenv("HOME_ASSISTANT_TOKEN"):
            data.setdefault("home_assistant", {})["token"] = os.getenv("HOME_ASSISTANT_TOKEN")
        
        # Calendar
        if os.getenv("CALENDAR_URL"):
            data.setdefault("calendar", {})["url"] = os.getenv("CALENDAR_URL")
        if os.getenv("CALENDAR_USERNAME"):
            data.setdefault("calendar", {})["username"] = os.getenv("CALENDAR_USERNAME")
        if os.getenv("CALENDAR_PASSWORD"):
            data.setdefault("calendar", {})["password"] = os.getenv("CALENDAR_PASSWORD")
        
        # Email
        if os.getenv("EMAIL_IMAP_SERVER"):
            data.setdefault("email", {})["imap_server"] = os.getenv("EMAIL_IMAP_SERVER")
        if os.getenv("EMAIL_IMAP_PORT"):
            data.setdefault("email", {})["imap_port"] = int(os.getenv("EMAIL_IMAP_PORT"))
        if os.getenv("EMAIL_SMTP_SERVER"):
            data.setdefault("email", {})["smtp_server"] = os.getenv("EMAIL_SMTP_SERVER")
        if os.getenv("EMAIL_SMTP_PORT"):
            data.setdefault("email", {})["smtp_port"] = int(os.getenv("EMAIL_SMTP_PORT"))
        if os.getenv("EMAIL_USERNAME"):
            data.setdefault("email", {})["username"] = os.getenv("EMAIL_USERNAME")
        if os.getenv("EMAIL_PASSWORD"):
            data.setdefault("email", {})["password"] = os.getenv("EMAIL_PASSWORD")
        
        # Web Search
        if os.getenv("WEB_SEARCH_URL"):
            data.setdefault("web_search", {})["url"] = os.getenv("WEB_SEARCH_URL")
        if os.getenv("WEB_SEARCH_API_KEY"):
            data.setdefault("web_search", {})["api_key"] = os.getenv("WEB_SEARCH_API_KEY")
        
        # LLM
        if os.getenv("OLLAMA_BASE_URL"):
            data.setdefault("llm", {})["base_url"] = os.getenv("OLLAMA_BASE_URL")
        if os.getenv("OLLAMA_MODEL"):
            data.setdefault("llm", {})["model"] = os.getenv("OLLAMA_MODEL")
        
        return data
    
    @classmethod
    def _from_dict(cls, data: Dict[str, Any]) -> "Settings":
        def get_section(key: str, dataclass_type):
            section_data = data.get(key, {})
            if not section_data:
                return dataclass_type()
            
            # Handle nested dataclasses for VoiceConfig
            if dataclass_type == VoiceConfig:
                return VoiceConfig(
                    wake_word=WakeWordConfig(**section_data.get("wake_word", {})),
                    vad=VADConfig(**section_data.get("vad", {})),
                    stt=STTConfig(**section_data.get("stt", {})),
                    tts=TTSConfig(**section_data.get("tts", {}))
                )
            
            # Handle nested dataclasses for MemoryConfig
            if dataclass_type == MemoryConfig:
                return MemoryConfig(
                    short_term=ShortTermMemoryConfig(**section_data.get("short_term", {})),
                    long_term=LongTermMemoryConfig(**section_data.get("long_term", {})),
                    episodic=EpisodicMemoryConfig(**section_data.get("episodic", {}))
                )
            
            # Handle nested dataclasses for VisionConfig
            if dataclass_type == VisionConfig:
                return VisionConfig(
                    screen_capture=ScreenCaptureConfig(**section_data.get("screen_capture", {})),
                    camera=CameraConfig(**section_data.get("camera", {}))
                )
            
            return dataclass_type(**section_data)
        
        return cls(
            system=get_section("system", SystemConfig),
            voice=get_section("voice", VoiceConfig),
            llm=get_section("llm", LLMConfig),
            memory=get_section("memory", MemoryConfig),
            plugins=get_section("plugins", PluginsConfig),
            home_assistant=get_section("home_assistant", HomeAssistantConfig),
            calendar=get_section("calendar", CalendarConfig),
            email=get_section("email", EmailConfig),
            web_search=get_section("web_search", WebSearchConfig),
            code_executor=get_section("code_executor", CodeExecutorConfig),
            vision=get_section("vision", VisionConfig),
            proactive=get_section("proactive", ProactiveConfig),
        )
    
    def save(self, path: str | Path = "config/settings.yaml") -> None:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        
        def to_dict(obj):
            if hasattr(obj, '__dataclass_fields__'):
                result = {}
                for key, value in obj.__dict__.items():
                    if hasattr(value, '__dataclass_fields__'):
                        result[key] = to_dict(value)
                    elif isinstance(value, list):
                        result[key] = [to_dict(v) if hasattr(v, '__dataclass_fields__') else v for v in value]
                    else:
                        result[key] = value
                return result
            return obj
        
        data = {
            "system": to_dict(self.system),
            "voice": to_dict(self.voice),
            "llm": to_dict(self.llm),
            "memory": to_dict(self.memory),
            "plugins": to_dict(self.plugins),
            "home_assistant": to_dict(self.home_assistant),
            "calendar": to_dict(self.calendar),
            "email": to_dict(self.email),
            "web_search": to_dict(self.web_search),
            "code_executor": to_dict(self.code_executor),
            "vision": to_dict(self.vision),
            "proactive": to_dict(self.proactive),
        }
        
        with open(path, "w") as f:
            yaml.dump(data, f, default_flow_style=False, sort_keys=False)


# Global settings instance
_settings: Optional[Settings] = None


def get_settings() -> Settings:
    global _settings
    if _settings is None:
        _settings = Settings.load()
    return _settings


def reload_settings(path: str | Path = "config/settings.yaml") -> Settings:
    global _settings
    _settings = Settings.load(path)
    return _settings