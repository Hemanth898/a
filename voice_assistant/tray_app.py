"""
RAM Windows System Tray Application.
Provides status indicators, quick access controls, microphone pausing,
WSL status checks, activity logs, and desktop dashboard launch.
"""

import threading
import time
from typing import Optional, Callable

try:
    from PIL import Image, ImageDraw
except ImportError:
    Image = None
    ImageDraw = None

try:
    import pystray
    from pystray import MenuItem as item
except ImportError:
    pystray = None
    item = None

import config
from security_manager import security


class TrayApp:
    """Manages the Windows 11 system tray icon and context menu for RAM."""

    STATUS_COLORS = {
        "STANDBY": "#3B82F6",     # Blue
        "LISTENING": "#EAB308",   # Amber / Yellow
        "PROCESSING": "#A855F7",  # Purple
        "SPEAKING": "#06B6D4",    # Cyan
        "PAUSED": "#6B7280",      # Gray
        "LOCKED": "#EF4444",      # Red
        "ERROR": "#DC2626",       # Crimson
    }

    def __init__(
        self,
        on_open_dashboard: Optional[Callable] = None,
        on_trigger_voice: Optional[Callable] = None,
        on_pause_listening: Optional[Callable] = None,
        on_resume_listening: Optional[Callable] = None,
        on_exit: Optional[Callable] = None,
    ):
        self.on_open_dashboard = on_open_dashboard
        self.on_trigger_voice = on_trigger_voice
        self.on_pause_listening = on_pause_listening
        self.on_resume_listening = on_resume_listening
        self.on_exit = on_exit

        self.current_status = "STANDBY"
        self.is_listening = True
        self.icon = None
        self._thread = None

    def _create_icon_image(self, color_hex: str) -> Image.Image:
        """Generates a clean 64x64 icon with RAM's badge."""
        img = Image.new("RGBA", (64, 64), color=(0, 0, 0, 0))
        draw = ImageDraw.Draw(img)

        # Draw outer circle
        draw.ellipse([4, 4, 60, 60], fill="#0F172A", outline=color_hex, width=3)
        # Draw inner status dot
        draw.ellipse([20, 20, 44, 44], fill=color_hex)
        # Draw central core
        draw.ellipse([28, 28, 36, 36], fill="#FFFFFF")
        return img

    def set_status(self, status: str):
        """Updates the tray icon color and tooltip based on state."""
        self.current_status = status.upper()
        if self.icon:
            color = self.STATUS_COLORS.get(self.current_status, "#3B82F6")
            self.icon.icon = self._create_icon_image(color)
            self.icon.title = f"RAM — {self.current_status}"

    def _toggle_listening(self):
        """Toggles microphone listening state."""
        self.is_listening = not self.is_listening
        if self.is_listening:
            self.set_status("STANDBY")
            if self.on_resume_listening:
                self.on_resume_listening()
        else:
            self.set_status("PAUSED")
            if self.on_pause_listening:
                self.on_pause_listening()

    def _view_activity_logs(self):
        """Opens the logs directory in Windows File Explorer."""
        import subprocess
        subprocess.Popen(f'explorer.exe "{config.LOGS_DIR}"', shell=True)

    def _check_wsl_quick(self):
        """Checks and displays WSL status in a background dialog or console."""
        from wsl_bridge import wsl
        stat = wsl.get_status()
        print(f"\n[WSL Status]: {stat}")

    def _build_menu(self) -> pystray.Menu:
        """Constructs the system tray context menu."""
        return pystray.Menu(
            item("🟢 Open Ram Dashboard", lambda: self.on_open_dashboard() if self.on_open_dashboard else None, default=True),
            item("🎤 Trigger Voice Command", lambda: self.on_trigger_voice() if self.on_trigger_voice else None),
            pystray.Menu.SEPARATOR,
            item("⏸️ Pause Listening", lambda: self._toggle_listening(), checked=lambda _: not self.is_listening),
            item("▶️ Resume Listening", lambda: self._toggle_listening(), checked=lambda _: self.is_listening),
            pystray.Menu.SEPARATOR,
            item("🐧 Check Ubuntu WSL Status", lambda: self._check_wsl_quick()),
            item("📜 View Activity Logs", lambda: self._view_activity_logs()),
            pystray.Menu.SEPARATOR,
            item("❌ Exit Ram", lambda: self._handle_exit()),
        )

    def _handle_exit(self):
        """Cleanly stops the tray icon and invokes exit callback."""
        if self.icon:
            self.icon.stop()
        if self.on_exit:
            self.on_exit()

    def run(self):
        """Runs the tray icon event loop (blocking or in dedicated thread)."""
        if not pystray or not Image:
            print("[TrayApp] pystray or PIL not available, tray disabled")
            return
        color = self.STATUS_COLORS.get(self.current_status, "#3B82F6")
        self.icon = pystray.Icon(
            name="RAM",
            icon=self._create_icon_image(color),
            title=f"RAM — {self.current_status}",
            menu=self._build_menu(),
        )
        self.icon.run()

    def run_detached(self):
        """Launches the system tray in a background daemon thread."""
        if not pystray or not Image:
            print("[TrayApp] pystray or PIL not available, tray disabled")
            return
        self._thread = threading.Thread(target=self.run, daemon=True, name="RamSystemTray")
        self._thread.start()
