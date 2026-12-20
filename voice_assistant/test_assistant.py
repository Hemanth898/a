"""
Comprehensive Acceptance Test Suite for RAM — Autonomous Personal AI Desktop Assistant.
Validates Assistant Identity, Always-Listening Mode, Windows Startup,
Session Lock/Unlock, Ubuntu WSL Integration, Autonomous Tools, Security,
and New JARVIS / OpenJarvis Capabilities.
"""

import os
import sys
import time
import unittest
from unittest.mock import Mock, patch

if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

import config
import languages
import aishu_tools
from commands import execute_command
from security_manager import security
from speech_listener import SpeechListener, listener
from voice_mood import infer_voice_delivery
from tts_engine import TTSEngine, vocal_style_context
from ai_brain import brain
from session_watcher import SessionWatcher
from startup_manager import get_startup_folder, is_startup_enabled, create_vbs_silent_launcher
from wsl_bridge import wsl
from core_engine import SingleInstanceLock


class TestRamAssistant(unittest.TestCase):

    def setUp(self):
        languages.set_active_language("english")

    # ── 1. Assistant Identity & Always-Listening ──────────────────
    def test_assistant_identity(self):
        """Verify assistant identity is RAM."""
        self.assertEqual(config.ASSISTANT_NAME, "RAM")
        self.assertEqual(config.SETTINGS.get("assistant_name"), "RAM")
        self.assertEqual(config.USER_TITLE, "Sir")
        self.assertEqual(config.USER_NAME, "Hemanth")

    # ── 2. Continuous Conversation Mode ──────────────────────────
    def test_continuous_conversation_mode(self):
        """Verify conversational state tracking."""
        listener.end_conversation()
        self.assertFalse(listener.is_in_active_conversation())

        listener.touch_conversation()
        self.assertTrue(listener.is_in_active_conversation())

        listener.end_conversation()
        self.assertFalse(listener.is_in_active_conversation())

    # ── 3. Session Lock & Unlock Detection ───────────────────────
    def test_session_lock_unlock_handling(self):
        """Verify listener pauses when locked and resumes when unlocked."""
        listener.resume_listening()
        self.assertTrue(listener.listening_enabled)

        # Simulate lock event
        listener.pause_listening()
        self.assertFalse(listener.listening_enabled)

        # Simulate unlock event
        listener.resume_listening()
        self.assertTrue(listener.listening_enabled)

        # Test live SessionWatcher lifecycle
        sw = SessionWatcher(on_lock_cb=lambda: None, on_unlock_cb=lambda: None)
        sw.start()
        time.sleep(0.3)
        self.assertTrue(sw.running)
        self.assertIsNotNone(sw._hwnd)
        sw.stop()
        time.sleep(0.3)
        self.assertFalse(sw.running)

    def test_microphone_not_available_is_reported(self):
        """Verify the listener reports a missing microphone instead of failing silently."""
        mic = SpeechListener()
        with patch("speech_listener.sr.Microphone") as mic_mock:
            mic_mock.list_microphone_names.return_value = []
            mic_mock.return_value.__enter__.side_effect = OSError("No microphone available")
            self.assertFalse(mic.is_microphone_available())

    def test_voice_delivery_estimation_and_tts_controls(self):
        """Voice cues are local and map to restrained speech-rate changes."""
        sample_rate = 16000
        sample_count = sample_rate * 2
        soft_pcm = b"\x00\x02" * sample_count
        loud_pcm = b"\xff\x3f" * sample_count

        self.assertEqual(
            infer_voice_delivery(soft_pcm, sample_rate, "hello there"),
            "soft",
        )
        self.assertEqual(
            infer_voice_delivery(
                loud_pcm, sample_rate, " ".join(["hello"] * 8)
            ),
            "high_energy",
        )
        self.assertEqual(
            infer_voice_delivery(b"", sample_rate, "hello"),
            "neutral",
        )
        self.assertEqual(
            infer_voice_delivery(b"\x00\x00" * sample_count, sample_rate, "hello"),
            "neutral",
        )
        self.assertEqual(TTSEngine._voice_controls("soft"), (-1, 85))
        self.assertEqual(TTSEngine._voice_controls("high_energy"), (1, 100))
        self.assertEqual(TTSEngine._voice_controls("neutral"), (0, 100))
        with vocal_style_context("soft"):
            self.assertIn("do not assume or state", brain._get_system_instruction())

    def test_listener_applies_voice_delivery_to_each_transcription(self):
        """The listener records a fresh cue, and disabling adaptation leaves it neutral."""
        speech_listener = SpeechListener()
        speech_listener._mic_checked = True
        speech_listener._is_calibrated = True
        pcm_data = b"\xff\x3f" * (16000 * 2)
        audio = Mock()
        audio.get_raw_data.return_value = pcm_data
        recognizer = speech_listener.recognizer

        with patch("speech_listener.sr.Microphone") as microphone, \
                patch("speech_listener.play_chime"), \
                patch("speech_listener.time.sleep"), \
                patch.object(recognizer, "listen", return_value=audio), \
                patch.object(recognizer, "recognize_google", return_value="hello " * 8):
            microphone.return_value.__enter__.return_value = object()
            with patch.dict(config.SETTINGS, {"voice_mood_adaptation": True}):
                speech_listener.listen()
            self.assertEqual(speech_listener.last_voice_style, "high_energy")

            with patch.dict(config.SETTINGS, {"voice_mood_adaptation": False}):
                speech_listener.listen()
            self.assertEqual(speech_listener.last_voice_style, "neutral")

    # ── 4. Ubuntu WSL 2 Integration ──────────────────────────────
    def test_wsl_bridge_integration(self):
        """Verify WSL detection, distro registration, and path translation."""
        stat = wsl.get_status()
        self.assertIn("default_distro", stat)
        self.assertIn("Ubuntu", stat.get("default_distro", "Ubuntu"))

        # Path translation
        win_path = r"C:\Users\Admin\Projects\analysis.py"
        wsl_path = wsl.path_to_wsl(win_path)
        self.assertEqual(wsl_path, "/mnt/c/Users/Admin/Projects/analysis.py")

        rev_win = wsl.path_to_windows(wsl_path)
        self.assertEqual(rev_win, win_path)

    # ── 5. Autonomous Workstation Tools ──────────────────────────
    def test_autonomous_tools_execution(self):
        """Verify file operations, telemetry, and shell execution."""
        telemetry = aishu_tools.get_system_telemetry()
        self.assertIn("CPU", telemetry)
        self.assertIn("RAM", telemetry)
        self.assertIn("Ubuntu WSL", telemetry)

        # File creation, read, delete
        test_file = str(config.BASE_DIR / "aishu_test_artifact.txt")
        w_res = aishu_tools.manage_file("write", test_file, "RAM Autonomous Test Payload")
        self.assertIn("successfully", w_res.lower())

        r_res = aishu_tools.manage_file("read", test_file)
        self.assertIn("RAM Autonomous Test Payload", r_res)

        d_res = aishu_tools.manage_file("delete", test_file)
        self.assertIn("deleted", d_res.lower())
        self.assertFalse(os.path.exists(test_file))

        # Shell command
        cmd_res = aishu_tools.execute_windows_command("Write-Output 'RAM_SYSTEM_TEST_OK'")
        self.assertIn("RAM_SYSTEM_TEST_OK", cmd_res)

        # Stark Protocols & Media Control
        prot_res = aishu_tools.execute_stark_protocol("stealth")
        self.assertIn("Protocol Zero", prot_res)

        media_res = aishu_tools.control_media("volume_up")
        self.assertIn("dispatched", media_res)

        # Verify expanded tool count (26 autonomous tools)
        self.assertGreaterEqual(len(aishu_tools.RAM_TOOLS), 25)

    # ── 6. New JARVIS / OpenJarvis Capabilities ──────────────────
    def test_new_jarvis_capabilities(self):
        """Verify speed test, brightness, process management, and network check."""
        # Process listing
        proc_res = aishu_tools.manage_processes("list")
        self.assertIn("Top processes", proc_res)

        # Network check
        net_res = aishu_tools.check_network_connectivity()
        self.assertTrue(len(net_res) > 0)

        # Notification
        notif_res = aishu_tools.send_desktop_notification("RAM Test", "Test notification")
        self.assertIn("Notification", notif_res)

        # 3-Tuple command execution test
        handled, should_continue, msg = execute_command("check network")
        self.assertTrue(handled)
        self.assertTrue(should_continue)
        self.assertTrue(len(msg) > 0)

        handled, should_continue, msg = execute_command("battery")
        self.assertTrue(handled)
        self.assertTrue(should_continue)
        self.assertIn("Power cells", msg)

    # ── 7. Security, Redaction & Audit Logs ───────────────────────
    def test_security_and_audit_logging(self):
        """Verify credential redaction, destructive command guards, and log writing."""
        safe, reason = security.is_safe_to_execute("rm -rf /")
        self.assertFalse(safe)

        safe, reason = security.is_safe_to_execute("format C:")
        self.assertFalse(safe)

        safe, reason = security.is_safe_to_execute("dir C:\\Users")
        self.assertTrue(safe)

        # Credential redaction
        secret_text = "Bearer ghp_123456789012345678901234567890123456 and api_key='secret123'"
        sanitized = security.redact_credentials(secret_text)
        self.assertNotIn("ghp_", sanitized)
        self.assertNotIn("secret123", sanitized)

        # Logging writes to disk
        security.log_command("test command", result_summary="test result")
        cmd_log = config.LOGS_DIR / "commands.log"
        self.assertTrue(cmd_log.exists())

    # ── 8. Single Instance Lock ──────────────────────────────────
    def test_single_instance_lock(self):
        """Verify duplicate instances are detected and prevented."""
        lock1 = SingleInstanceLock("Local\\RamTestLock_Mutex")
        acquired1 = lock1.acquire()
        self.assertTrue(acquired1)

        lock2 = SingleInstanceLock("Local\\RamTestLock_Mutex")
        acquired2 = lock2.acquire()
        self.assertFalse(acquired2)

        lock1.release()

    # ── 9. Windows Startup Configuration ─────────────────────────
    def test_startup_manager(self):
        """Verify silent VBS launcher and startup directory detection."""
        vbs = create_vbs_silent_launcher()
        self.assertTrue(vbs.exists())
        self.assertTrue(vbs.name.endswith(".vbs"))

        folder = get_startup_folder()
        self.assertTrue(folder.exists())


if __name__ == "__main__":
    unittest.main()
