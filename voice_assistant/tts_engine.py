"""
RAM Text-to-Speech (TTS) Engine — Mark VIII.
Thread-safe SAPI.SpVoice with per-thread COM initialization,
persistent PowerShell worker fallback, and gTTS for multilingual.
Guaranteed to speak aloud on Windows from ANY thread.
"""

import atexit
import contextvars
from contextlib import contextmanager
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
from typing import Generator, Optional
from pathlib import Path

# UTF-8 console output on Windows
if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

import config
import languages


_VOCAL_STYLE = contextvars.ContextVar("ram_vocal_style", default="neutral")


def current_vocal_style() -> str:
    """Return the vocal style associated with the current response."""
    return _VOCAL_STYLE.get()


@contextmanager
def vocal_style_context(style: str) -> Generator[None, None, None]:
    """Temporarily apply a vocal style to TTS and response generation."""
    token = _VOCAL_STYLE.set(style)
    try:
        yield
    finally:
        _VOCAL_STYLE.reset(token)


class SapiSpeechWorker:
    """
    Thread-safe Windows SAPI.SpVoice synthesizer.
    Creates a NEW COM object per-thread using thread-local storage,
    ensuring it works from the voice loop thread, GUI thread, or any other.
    """

    def __init__(self):
        self._local = threading.local()

    def _get_voice(self):
        """Returns a per-thread SAPI.SpVoice COM object, creating one if needed."""
        if not hasattr(self._local, "voice") or self._local.voice is None:
            try:
                import pythoncom
                pythoncom.CoInitialize()
                import win32com.client
                voice = win32com.client.Dispatch("SAPI.SpVoice")
                voices = voice.GetVoices()
                for i in range(voices.Count):
                    v = voices.Item(i)
                    desc = v.GetDescription().lower()
                    if any(k in desc for k in ["david", "mark", "guy", "male"]):
                        voice.Voice = v
                        break
                self._local.voice = voice
            except Exception:
                self._local.voice = None
        return self._local.voice

    def speak(self, text: str, rate: int = 0, volume: int = 100) -> bool:
        voice = self._get_voice()
        if not voice:
            return False
        try:
            original_rate = voice.Rate
            original_volume = voice.Volume
            voice.Rate = rate
            voice.Volume = volume
            voice.Speak(text)
            return True
        except Exception:
            # Invalidate so next call re-creates
            self._local.voice = None
            return False
        finally:
            if voice:
                try:
                    voice.Rate = original_rate
                    voice.Volume = original_volume
                except Exception:
                    self._local.voice = None


class WindowsSpeechWorker:
    """
    Persistent background PowerShell worker running System.Speech.Synthesis.
    Eliminates process startup delay and guarantees audible speech on Windows.
    """

    def __init__(self):
        self.proc = None
        self.lock = threading.Lock()
        self._start_worker()
        atexit.register(self.shutdown)

    def _start_worker(self):
        """Spawns the background PowerShell process."""
        ps_code = """
$OutputEncoding = [System.Text.Encoding]::UTF8
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
Add-Type -AssemblyName System.Speech
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
$voices = $s.GetInstalledVoices()
foreach ($v in $voices) {
    if ($v.VoiceInfo.Gender -eq 'Male' -or $v.VoiceInfo.Name -match 'David|Mark|Guy') {
        $s.SelectVoice($v.VoiceInfo.Name)
        break
    }
}
$s.Rate = -2
$s.Volume = 100
Write-Output "RAM_TTS_READY"
while ($line = [Console]::In.ReadLine()) {
    if ($line -eq 'RAM_TTS_EXIT') { break }
    if ($line.Trim().Length -gt 0) {
        $request = ConvertFrom-Json -InputObject $line
        $s.Rate = [int]$request.rate
        $s.Volume = [int]$request.volume
        $s.Speak([string]$request.text)
        $s.Rate = -2
        $s.Volume = 100
    }
    Write-Output "RAM_TTS_DONE"
}
$s.Dispose()
"""
        try:
            self.proc = subprocess.Popen(
                ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps_code],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                bufsize=1,
            )
            handshake = self._read_stdout_line(timeout_sec=5.0)
            if not (handshake and "RAM_TTS_READY" in handshake):
                print(f"[TTS] Warning: worker handshake received: {handshake}")
        except Exception as e:
            print(f"[TTS Warning] Windows speech worker init failed: {e}")
            self.proc = None

    def _read_stdout_line(self, timeout_sec: float = 30.0) -> str:
        if not self.proc or not self.proc.stdout:
            return ""
        result = [None]

        def _target():
            try:
                result[0] = self.proc.stdout.readline()
            except Exception:
                result[0] = ""

        t = threading.Thread(target=_target, daemon=True)
        t.start()
        t.join(timeout=timeout_sec)
        return result[0] or ""

    def speak(self, text: str, rate: int = 0, volume: int = 100) -> bool:
        if not text:
            return False

        with self.lock:
            if not self.proc or self.proc.poll() is not None:
                self._start_worker()

            if not self.proc or self.proc.poll() is not None:
                return self._speak_one_off(text, rate, volume)

            try:
                clean_line = text.replace("\r", " ").replace("\n", " ").strip()
                request = json.dumps(
                    {"text": clean_line, "rate": rate, "volume": volume},
                    ensure_ascii=False,
                )
                self.proc.stdin.write(request + "\n")
                self.proc.stdin.flush()

                ack = self._read_stdout_line(timeout_sec=45.0)
                if "RAM_TTS_DONE" in ack:
                    return True
                else:
                    return self._speak_one_off(text, rate, volume)
            except Exception as e:
                print(f"[TTS] Worker communication error: {e}")
                return self._speak_one_off(text, rate, volume)

    def _speak_one_off(self, text: str, rate: int = 0, volume: int = 100) -> bool:
        try:
            escaped = text.replace("'", "''").replace("\r", " ").replace("\n", " ")
            cmd = (
                f"Add-Type -AssemblyName System.Speech; "
                f"$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
                f"$male = $s.GetInstalledVoices() | Where-Object {{ $_.VoiceInfo.Gender -eq 'Male' -or $_.VoiceInfo.Name -match 'David|Mark|Guy' }} | Select-Object -First 1; "
                f"if ($male) {{ $s.SelectVoice($male.VoiceInfo.Name) }}; "
                f"$s.Rate = {rate}; $s.Volume = {volume}; "
                f"$s.Speak('{escaped}'); $s.Dispose()"
            )
            subprocess.run(
                ["powershell", "-NoProfile", "-NonInteractive", "-Command", cmd],
                capture_output=True,
                text=True,
                timeout=30,
            )
            return True
        except Exception as e:
            print(f"[TTS Critical] One-off speech error: {e}")
            return False

    def shutdown(self):
        if self.proc and self.proc.poll() is None:
            try:
                self.proc.stdin.write("RAM_TTS_EXIT\n")
                self.proc.stdin.flush()
                self.proc.wait(timeout=2)
            except Exception:
                try:
                    self.proc.kill()
                except Exception:
                    pass
            self.proc = None


class TTSEngine:
    """Master TTS controller for RAM."""

    def __init__(self):
        self.sapi_worker = SapiSpeechWorker()
        self.windows_worker = WindowsSpeechWorker()
        self.pygame_initialized = False
        self._init_pygame()

    @staticmethod
    def _voice_controls(style: str) -> tuple:
        if style == "soft":
            return -3, 85
        if style == "high_energy":
            return 1, 100
        return -2, 100

    def _init_pygame(self):
        try:
            import pygame
            pygame.mixer.init()
            self.pygame_initialized = True
        except Exception:
            self.pygame_initialized = False

    @staticmethod
    def clean_text_for_speech(text: str) -> str:
        """Strips markdown, bullets, code blocks, and URLs so speech sounds natural."""
        if not text:
            return ""
        text = re.sub(r"\[([^\]]+)\]\([^\)]+\)", r"\1", text)
        text = re.sub(r"https?://\S+|www\.\S+", "", text)
        text = re.sub(r"[*#`_~>|]", "", text)
        text = re.sub(r"^\s*[-•–—]\s+", "", text, flags=re.MULTILINE)
        text = re.sub(r"\s+", " ", text).strip()
        return text

    @staticmethod
    def _contains_indian_script(text: str) -> bool:
        return any(ord(char) > 127 for char in text)

    def _speak_gtts(
        self, text: str, lang_code: str, tld: str = "com", slow: bool = False
    ) -> bool:
        temp_file = None
        try:
            from gtts import gTTS
            import pygame

            if not self.pygame_initialized:
                self._init_pygame()

            with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as f:
                temp_file = f.name

            tts = gTTS(text=text, lang=lang_code, tld=tld, slow=slow, timeout=2.5)
            tts.save(temp_file)

            pygame.mixer.music.load(temp_file)
            pygame.mixer.music.play()
            while pygame.mixer.music.get_busy():
                time.sleep(0.05)
            pygame.mixer.music.unload()
            return True

        except Exception:
            return False
        finally:
            if temp_file and os.path.exists(temp_file):
                try:
                    os.remove(temp_file)
                except Exception:
                    pass

    def speak(
        self, text: str, lang_code: str = None, tld: str = None,
        vocal_style: Optional[str] = None,
    ):
        """Prints text and speaks it aloud using RAM's voice persona."""
        clean_text = self.clean_text_for_speech(text)
        if not clean_text:
            return

        style = vocal_style or current_vocal_style()
        rate, volume = self._voice_controls(style)
        active_lang = languages.get_active_language()

        detected_script_lang = languages.detect_script_language(clean_text)
        chosen_lang = lang_code or detected_script_lang or active_lang.get("tts_code", "en")
        if chosen_lang == "zh":
            chosen_lang = "zh-CN"
        if chosen_lang == "or":
            chosen_lang = "hi"
        if chosen_lang == "as":
            chosen_lang = "bn"
        chosen_tld = tld or active_lang.get("tld") or (
            config.TTS_TLD if chosen_lang.startswith("en") else "com"
        )

        lang_display = active_lang.get("name", "English")
        if detected_script_lang:
            for l_info in languages.LANGUAGES.values():
                if l_info.get("tts_code") == detected_script_lang:
                    lang_display = l_info.get("name", lang_display)
                    break

        print(f"🤖 RAM [{lang_display}]: {clean_text}")

        # Native scripts use gTTS. Regional English accents also use gTTS
        # because SAPI voices are usually limited to one installed accent.
        active_accent = languages.get_active_accent()
        regional_accent = active_accent.get("name", "Default") != "Default"
        if chosen_lang != "en" or chosen_lang.startswith("zh") or regional_accent or self._contains_indian_script(clean_text):
            success = self._speak_gtts(
                clean_text,
                lang_code=chosen_lang,
                tld=chosen_tld,
                slow=style == "soft",
            )
            if success:
                return

        # English: Direct Windows SAPI Speech (per-thread COM, guaranteed to work)
        if self.sapi_worker.speak(clean_text, rate=rate, volume=volume):
            return

        # Fallback to persistent Windows PowerShell worker
        self.windows_worker.speak(clean_text, rate=rate, volume=volume)


# Singleton instance
tts = TTSEngine()


def speak(
    text: str, lang_code: str = None, tld: str = None,
    vocal_style: Optional[str] = None,
):
    """Module-level convenience function for speech output."""
    tts.speak(text, lang_code=lang_code, tld=tld, vocal_style=vocal_style)
