"""
RAM Windows 11 Session Watcher.
Detects workstation lock and unlock events via Windows Terminal Services (WTS) API.
Coordinates pausing listening on lock and instant availability upon unlock.
"""

import threading
import time
from typing import Callable, Optional

try:
    import win32api
    import win32con
    import win32gui
    import win32ts
except ImportError:
    win32api = win32con = win32gui = win32ts = None

from security_manager import security

# WTS Event constants
WM_WTSSESSION_CHANGE = 0x02B1
WTS_SESSION_LOCK = 0x7
WTS_SESSION_UNLOCK = 0x8
WTS_SESSION_LOGON = 0x5
WTS_SESSION_LOGOFF = 0x6


class SessionWatcher:
    """Listens for Windows 11 lock and unlock events using WTSRegisterSessionNotification."""

    def __init__(self, on_lock_cb: Optional[Callable] = None, on_unlock_cb: Optional[Callable] = None):
        self.on_lock_cb = on_lock_cb
        self.on_unlock_cb = on_unlock_cb
        self.is_locked = False
        self.running = False
        self._thread = None
        self._hwnd = None
        self._class_atom = None
        self._hinstance = None

    def start(self):
        """Starts the session notification message loop in a background daemon thread."""
        if not win32api or not win32gui or not win32ts:
            print("[SessionWatcher] pywin32 not available, session watching disabled")
            return
        if self.running:
            return
        self.running = True
        self._thread = threading.Thread(target=self._run_message_loop, daemon=True, name="RamSessionWatcher")
        self._thread.start()

    def _run_message_loop(self):
        """Creates hidden Win32 window and pumps Windows messages."""
        try:
            def wnd_proc(hwnd, msg, wparam, lparam):
                if msg == WM_WTSSESSION_CHANGE:
                    event_code = int(wparam)
                    if event_code == WTS_SESSION_LOCK:
                        self._handle_lock()
                    elif event_code in (WTS_SESSION_UNLOCK, WTS_SESSION_LOGON):
                        self._handle_unlock()
                    return 0
                elif msg == win32con.WM_DESTROY:
                    win32gui.PostQuitMessage(0)
                    return 0
                return win32gui.DefWindowProc(hwnd, msg, wparam, lparam)

            wc = win32gui.WNDCLASS()
            wc.lpfnWndProc = wnd_proc
            wc.lpszClassName = f"RamSessionWatcher_{id(self)}_{int(time.time())}"
            self._hinstance = win32api.GetModuleHandle(None)
            wc.hInstance = self._hinstance
            self._class_atom = win32gui.RegisterClass(wc)

            self._hwnd = win32gui.CreateWindow(
                self._class_atom,
                "RamSessionWatcherWindow",
                0, 0, 0, 0, 0,
                0, 0, wc.hInstance, None
            )

            win32ts.WTSRegisterSessionNotification(self._hwnd, win32ts.NOTIFY_FOR_THIS_SESSION)
            security.log_startup("Windows 11 WTS Session notification registered successfully.")

            # Pump messages until WM_QUIT
            win32gui.PumpMessages()

        except Exception as e:
            security.log_error(f"SessionWatcher message loop exception: {e}", context="SessionWatcher")
        finally:
            self._cleanup()

    def _cleanup(self):
        if self._hwnd:
            try:
                win32ts.WTSUnRegisterSessionNotification(self._hwnd)
            except Exception:
                pass
            try:
                win32gui.DestroyWindow(self._hwnd)
            except Exception:
                pass
            self._hwnd = None
        if self._class_atom and self._hinstance:
            try:
                win32gui.UnregisterClass(self._class_atom, self._hinstance)
            except Exception:
                pass
            self._class_atom = None

    def _handle_lock(self):
        """Called when Windows lock screen engages."""
        self.is_locked = True
        security.log("activity", "Workstation locked. Pausing wake-word listener to preserve resources and privacy.")
        print("\n🔒 [RAM] Workstation locked. Microphone listener in standby.")
        if self.on_lock_cb:
            try:
                self.on_lock_cb()
            except Exception as e:
                security.log_error(f"on_lock_cb error: {e}")

    def _handle_unlock(self):
        """Called when Windows is unlocked."""
        self.is_locked = False
        security.log("activity", "Workstation unlocked. Reactivating wake-word listener and checking services.")
        print("\n🔓 [RAM] Workstation unlocked. Assistant online and listening for 'Ram'.")
        if self.on_unlock_cb:
            try:
                self.on_unlock_cb()
            except Exception as e:
                security.log_error(f"on_unlock_cb error: {e}")

    def stop(self):
        """Stops the session watcher."""
        self.running = False
        if self._hwnd:
            try:
                win32gui.PostMessage(self._hwnd, win32con.WM_DESTROY, 0, 0)
            except Exception:
                pass
