"""
RAM Speech Recognition & Wake-Word Listening Subsystem.
Lightweight acoustic & phrase detection for 'Ram', continuous conversational window,
voice activity detection, lock-state microphone release, and tactile audio feedback
using native Windows .wav chimes for instant, guaranteed-audible mic cues.
"""

import os
import sys
import time
import threading
import winsound
from typing import Optional, Tuple

if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

import speech_recognition as sr

import config
import languages
from security_manager import security
from voice_mood import infer_voice_delivery


# ═══════════════════════════════════════════════════════════════
#  TACTILE AUDIO FEEDBACK — Instant, guaranteed-audible chimes
#  Uses native Windows .wav files from C:\Windows\Media for
#  zero-latency, zero-dependency playback via winsound.
# ═══════════════════════════════════════════════════════════════

# Map chime types to Windows built-in sounds
_CHIME_MAP = {
    "wake":           os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Media", "Speech On.wav"),
    "listening":      os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Media", "Speech On.wav"),
    "done_listening": os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Media", "Speech Off.wav"),
    "error":          os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Media", "Speech Misrecognition.wav"),
    "standby":        os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Media", "Speech Sleep.wav"),
}


def play_chime(chime_type: str):
    """
    Plays instant, guaranteed-audible tactile audio feedback chime.
    Uses native Windows .wav files for zero-latency playback.
    chime_type: 'wake', 'listening', 'done_listening', 'error', 'standby'
    """
    def _play():
        try:
            wav_path = _CHIME_MAP.get(chime_type, "")
            if wav_path and os.path.isfile(wav_path):
                winsound.PlaySound(wav_path, winsound.SND_FILENAME | winsound.SND_NODEFAULT)
            else:
                # Fallback to system beep if wav not found
                winsound.MessageBeep(winsound.MB_OK)
        except Exception:
            try:
                winsound.MessageBeep(winsound.MB_OK)
            except Exception:
                pass

    # Non-blocking: play in background thread so it doesn't stall the voice loop
    threading.Thread(target=_play, daemon=True).start()


class SpeechListener:
    """RAM microphone capture, wake-word detection, and continuous conversation engine."""

    def __init__(self):
        self.recognizer = sr.Recognizer()
        self.recognizer.dynamic_energy_threshold = True
        self.recognizer.pause_threshold = 1.2
        self.recognizer.non_speaking_duration = 0.5
        self.recognizer.energy_threshold = 300
        self._is_calibrated = False
        self._mic_checked = None

        # State controls
        self.listening_enabled = True
        self.in_conversation = False
        self.last_interaction_time = 0.0
        self.last_voice_style = "neutral"

    def is_microphone_available(self) -> bool:
        """Returns True when the system exposes at least one usable microphone."""
        if self._mic_checked is not None:
            return self._mic_checked

        try:
            names = sr.Microphone.list_microphone_names()
            if names:
                self._mic_checked = True
                return True
        except Exception:
            pass

        try:
            with sr.Microphone() as source:
                self._mic_checked = True
                return True
        except Exception as e:
            print(f"[SpeechListener] No usable microphone detected: {e}")
            security.log_error(f"Microphone unavailable: {e}", context="SpeechListener")
            self._mic_checked = False
            return False

    def calibrate(self, duration: float = None):
        """Calibrates microphone threshold against ambient room noise."""
        duration = duration or config.AMBIENT_CALIBRATION_DURATION
        if not self.is_microphone_available():
            return
        try:
            with sr.Microphone() as source:
                print(f"🎙️  Calibrating microphone for ambient noise ({duration}s)...")
                self.recognizer.adjust_for_ambient_noise(source, duration=duration)
                self._is_calibrated = True
                print(f"✅ Microphone calibrated. Energy threshold: {int(self.recognizer.energy_threshold)}")
        except Exception as e:
            print(f"[SpeechListener Warning] Microphone calibration skipped: {e}")
            security.log_error(f"Mic calibration error: {e}", context="SpeechListener")

    def pause_listening(self):
        """Pauses microphone monitoring (used during lock or manual tray pause)."""
        self.listening_enabled = False
        self.in_conversation = False
        security.log("activity", "Microphone listening paused.")

    def resume_listening(self):
        """Resumes microphone monitoring upon unlock or manual tray resume."""
        self.listening_enabled = True
        security.log("activity", "Microphone listening resumed.")

    def is_in_active_conversation(self) -> bool:
        """Checks if user is currently inside the continuous conversation window."""
        if not self.in_conversation:
            return False
        elapsed = time.time() - self.last_interaction_time
        if elapsed < config.CONVERSATION_TIMEOUT:
            return True
        self.in_conversation = False
        return False

    def touch_conversation(self):
        """Refreshes active conversation timestamp."""
        self.in_conversation = True
        self.last_interaction_time = time.time()

    def end_conversation(self):
        """Closes active conversation and returns to standby."""
        self.in_conversation = False
        self.last_interaction_time = 0.0
        play_chime("standby")

    def extract_wake_word(self, spoken_text: str) -> Tuple[bool, str]:
        """
        Detects designated wake word ('Ram' or configured trigger).
        Includes common Google STT phonetic variants.
        Returns (wake_word_found: bool, remaining_command: str).
        """
        text = spoken_text.lower().strip()
        wake_words = [
            config.SETTINGS.get("wake_word", config.DEFAULT_WAKE_WORD).lower(),
            *config.WAKE_WORD_ALIASES,
        ]
        # Sort by length descending so longer phrases match first
        wake_words = sorted(set(wake_words), key=len, reverse=True)

        for ww in wake_words:
            if ww in text:
                play_chime("wake")
                idx = text.find(ww)
                cmd = text[idx + len(ww):].strip().lstrip(",.?! ")
                return True, cmd
        return False, ""

    def listen(
        self,
        status_msg: str = None,
        timeout: int = None,
        phrase_time_limit: int = None,
        language: str = None,
    ) -> str:
        """
        Captures speech from microphone and transcribes via Google Speech API.
        Plays guaranteed-audible Windows .wav chime on mic open and close.
        """
        if not self.listening_enabled:
            time.sleep(0.5)
            return ""

        if not self.is_microphone_available():
            print("[SpeechListener] Microphone unavailable. Please check the system microphone and input permissions.")
            return ""

        timeout = timeout or config.LISTEN_TIMEOUT
        phrase_time_limit = phrase_time_limit or config.PHRASE_TIME_LIMIT

        active = languages.get_active_language()
        stt_lang = language or active.get("stt_code", "en-IN")

        if status_msg is None:
            status_msg = f"🎤 Listening [{active['name']}]..."

        self.last_voice_style = "neutral"
        try:
            with sr.Microphone() as source:
                if not self._is_calibrated:
                    self.recognizer.adjust_for_ambient_noise(source, duration=0.4)
                    self._is_calibrated = True

                print(status_msg, flush=True)

                # ★ PLAY LISTENING CHIME — user hears this and knows to speak
                play_chime("listening")
                # Small delay so chime finishes before mic captures
                time.sleep(0.15)

                audio = self.recognizer.listen(
                    source,
                    timeout=timeout,
                    phrase_time_limit=phrase_time_limit,
                )

            # ★ PLAY DONE CHIME — user hears this and knows mic is closed
            play_chime("done_listening")

            text = self.recognizer.recognize_google(audio, language=stt_lang).strip()
            if text:
                if config.SETTINGS.get("voice_mood_adaptation", True):
                    pcm_data = audio.get_raw_data(convert_rate=16000, convert_width=2)
                    self.last_voice_style = infer_voice_delivery(
                        pcm_data, 16000, text
                    )
                print(f"👤 {config.USER_NAME} [{active['name']}]: {text}")
                security.log_voice(f"Transcribed: '{text}' ({active['name']})")
            return text

        except sr.WaitTimeoutError:
            return ""
        except sr.UnknownValueError:
            return ""
        except sr.RequestError as e:
            print(f"[SpeechListener] Speech service request failed: {e}")
            security.log_error(f"Speech service request error: {e}", context="listen")
            play_chime("error")
            return ""
        except Exception as e:
            security.log_error(f"Microphone error: {e}", context="listen")
            time.sleep(0.5)
            return ""


# Global Singleton
listener = SpeechListener()


def listen(
    status_msg: str = None,
    timeout: int = None,
    phrase_time_limit: int = None,
    language: str = None,
) -> str:
    """Convenience module function for speech input."""
    return listener.listen(
        status_msg=status_msg,
        timeout=timeout,
        phrase_time_limit=phrase_time_limit,
        language=language,
    )
