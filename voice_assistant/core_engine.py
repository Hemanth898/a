"""
RAM Background Core Engine — Mark IX.
Always-listening mode: no wake word required.
Listens → Processes → Speaks → Listens again.
"""

import ctypes
import os
import sys
import threading
import time

import config
import languages
from ai_brain import brain, ask_gemini
from commands import execute_command
from security_manager import security
from session_watcher import SessionWatcher
from speech_listener import listener, listen, play_chime
from tray_app import TrayApp
from tts_engine import speak, vocal_style_context
from wsl_bridge import wsl


class SingleInstanceLock:
    """Enforces single-instance execution via Windows Named Mutex."""

    def __init__(self, mutex_name: str = "Local\\RamAssistant_SingleInstance_Mutex"):
        self.mutex_name = mutex_name
        self.mutex = None

    def acquire(self) -> bool:
        kernel32 = ctypes.windll.kernel32
        ERROR_ALREADY_EXISTS = 183
        self.mutex = kernel32.CreateMutexW(None, False, self.mutex_name)
        last_error = kernel32.GetLastError()
        if last_error == ERROR_ALREADY_EXISTS:
            return False
        return True

    def release(self):
        if self.mutex:
            ctypes.windll.kernel32.CloseHandle(self.mutex)
            self.mutex = None


class RamCoreEngine:
    """Central orchestrator for RAM — always-listening mode."""

    def __init__(self):
        self.lock = SingleInstanceLock()
        self.running = False
        self.tray = None
        self.dashboard = None
        self.session_watcher = None
        self._voice_thread = None

    def start(self, start_gui: bool = False):
        """Initializes all background components and starts execution."""
        if not self.lock.acquire():
            print("[RAM] Another instance is already running. Exiting.")
            sys.exit(0)

        self.running = True
        security.log_startup("RAM Core Engine starting up.")

        # Background WSL init
        threading.Thread(target=self._init_wsl_background, daemon=True).start()

        # Session Watcher (Lock/Unlock)
        if config.SETTINGS.get("pause_listening_on_lock", True):
            self.session_watcher = SessionWatcher(
                on_lock_cb=self._on_workstation_locked,
                on_unlock_cb=self._on_workstation_unlocked,
            )
            self.session_watcher.start()

        # System Tray
        self.tray = TrayApp(
            on_open_dashboard=self.open_dashboard,
            on_trigger_voice=self.trigger_voice_turn,
            on_pause_listening=self.pause_listening,
            on_resume_listening=self.resume_listening,
            on_exit=self.stop,
        )
        self.tray.run_detached()

        # Microphone Calibration
        listener.calibrate()

        # Announce Startup
        greeting = f"All systems operational. {config.ASSISTANT_NAME} online and ready, {config.USER_TITLE}. I'm listening."
        speak(greeting)
        if self.tray:
            self.tray.set_status("LISTENING")

        # Start Always-Listening Loop
        self._voice_thread = threading.Thread(
            target=self._voice_loop, daemon=True, name="RamVoiceLoop"
        )
        self._voice_thread.start()

        # GUI or keep-alive
        if start_gui:
            self.open_dashboard()
        else:
            while self.running:
                time.sleep(1.0)

    def _init_wsl_background(self):
        stat = wsl.get_status()
        if stat.get("running"):
            security.log_wsl(f"Ubuntu WSL active ({stat.get('default_distro')}, kernel {stat.get('kernel')})")
        else:
            security.log_wsl("Ubuntu WSL initialized in standby.")

    def _on_workstation_locked(self):
        listener.pause_listening()
        if self.tray:
            self.tray.set_status("LOCKED")
        if self.dashboard:
            self.dashboard.update_status_badge("PAUSED")

    def _on_workstation_unlocked(self):
        listener.resume_listening()
        if self.tray:
            self.tray.set_status("LISTENING")
        if self.dashboard:
            self.dashboard.update_status_badge("LISTENING")
            self.dashboard.update_telemetry()

    def pause_listening(self):
        listener.pause_listening()
        if self.tray:
            self.tray.set_status("PAUSED")

    def resume_listening(self):
        listener.resume_listening()
        if self.tray:
            self.tray.set_status("LISTENING")

    def open_dashboard(self):
        from aishu_gui import RamDashboard
        if not self.dashboard:
            self.dashboard = RamDashboard(core_engine=self)
        self.dashboard.show()

    def trigger_voice_turn(self):
        threading.Thread(target=self._manual_voice_turn, daemon=True).start()

    def _manual_voice_turn(self):
        if self.tray:
            self.tray.set_status("LISTENING")
        if self.dashboard:
            self.dashboard.update_status_badge("LISTENING")

        speak(f"Yes {config.USER_TITLE}, I'm listening.")
        cmd = listen(status_msg="🎤 Awaiting command...", timeout=8)
        if cmd:
            self.process_command(cmd, is_voice=True)

        if self.tray:
            self.tray.set_status("LISTENING")
        if self.dashboard:
            self.dashboard.update_status_badge("LISTENING")

    def process_command(self, cmd_text: str, is_voice: bool = True) -> str:
        """
        Processes command through fast-path local commands or Gemini cognitive core.
        ALL paths return a 3-tuple from execute_command now.
        """
        if not cmd_text:
            return ""

        if self.tray:
            self.tray.set_status("PROCESSING")
        if self.dashboard:
            self.dashboard.update_status_badge("PROCESSING")
            self.dashboard.append_message("User", cmd_text)

        # Keep conversation alive
        listener.touch_conversation()

        voice_style = "neutral"
        if is_voice and config.SETTINGS.get("voice_mood_adaptation", True):
            voice_style = listener.last_voice_style

        with vocal_style_context(voice_style):
            # 1. Try local fast-path commands (always returns 3-tuple now)
            handled, should_continue, local_msg = execute_command(cmd_text)

            if not should_continue:
                self.stop()
                return "RAM shutting down."

            if handled:
                # Local command already spoke its response inside the handler
                res = local_msg
            else:
                # 2. Forward to Gemini Autonomous Cognitive Core
                res = ask_gemini(cmd_text, speak_output=True)

        # Update UI
        if self.tray:
            self.tray.set_status("LISTENING")
        if self.dashboard:
            self.dashboard.update_status_badge("LISTENING")
            if res:
                self.dashboard.append_message("RAM", res)

        return res

    def _voice_loop(self):
        """
        Always-listening voice loop — NO wake word needed.
        Continuously listens for commands and processes them immediately.
        """
        while self.running:
            try:
                if not listener.listening_enabled:
                    time.sleep(0.5)
                    continue

                active_lang = languages.get_active_language()

                # Always listen for the next command
                phrase = listen(
                    status_msg=f"🎤 Listening [{active_lang['name']}]...",
                    timeout=config.LISTEN_TIMEOUT,
                    phrase_time_limit=config.PHRASE_TIME_LIMIT,
                )

                if not phrase:
                    # No speech detected, loop again
                    continue

                # Got speech — process it immediately
                print(f"📝 Command received: '{phrase}'")
                self.process_command(phrase, is_voice=True)

                # Brief pause after TTS finishes to avoid capturing speaker echo
                time.sleep(0.3)

            except Exception as e:
                security.log_error(f"Voice loop error: {e}", context="_voice_loop")
                time.sleep(0.5)

    def stop(self):
        """Gracefully terminates RAM background services."""
        self.running = False
        security.log_startup("RAM Core Engine shutting down.")
        try:
            speak(f"Core protocols disengaged. Have a pleasant day, {config.USER_TITLE}.")
        except Exception:
            pass
        if self.dashboard:
            try:
                self.dashboard.destroy()
            except Exception:
                pass
        if self.tray:
            try:
                self.tray.stop()
            except Exception:
                pass
        if self.session_watcher:
            try:
                self.session_watcher.stop()
            except Exception:
                pass
        self.lock.release()
        sys.exit(0)


# Global Engine Instance
core = RamCoreEngine()
