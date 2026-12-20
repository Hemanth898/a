"""
RAM Modern Desktop Dashboard GUI.
Lightweight, attractive dark-mode interface with live conversation view,
text/voice input, WSL connection monitor, system health, and settings.
"""

import threading
import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox
import datetime
import subprocess

import config
from security_manager import security
from wsl_bridge import wsl


class RamDashboard:
    """Desktop UI for RAM with seamless background integration."""

    def __init__(self, core_engine=None):
        self.core = core_engine
        self.root = None
        self.is_open = False
        self._lock = threading.Lock()

    def show(self):
        """Displays or focuses the dashboard window."""
        with self._lock:
            if self.root:
                try:
                    self.is_open = True
                    self.root.after(0, lambda: (self.root.deiconify(), self.root.lift(), self.root.focus_force()))
                    return
                except Exception:
                    self.root = None

            # Spawn GUI in a dedicated background thread to prevent blocking
            t = threading.Thread(target=self._build_gui, daemon=True, name="RamDashboardThread")
            t.start()

    def _build_gui(self):
        self.root = tk.Tk()
        self.root.title("RAM — Autonomous Personal AI Desktop Assistant")
        self.root.geometry("880x640")
        self.root.minsize(740, 500)
        self.root.configure(bg="#0B0F19")

        self.is_open = True
        self.root.protocol("WM_DELETE_WINDOW", self.hide)

        # Style configuration
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TFrame", background="#0B0F19")
        style.configure("TLabel", background="#0B0F19", foreground="#F8FAFC", font=("Segoe UI", 10))
        style.configure("TButton", background="#1E293B", foreground="#F8FAFC", font=("Segoe UI", 9, "bold"))
        style.map("TButton", background=[("active", "#3B82F6")])

        # ── Header ─────────────────────────────────────────────
        header_frame = tk.Frame(self.root, bg="#0F172A", height=70, padx=20, pady=12)
        header_frame.pack(fill=tk.X)

        title_lbl = tk.Label(
            header_frame,
            text="✨ RAM",
            font=("Segoe UI", 18, "bold"),
            bg="#0F172A",
            fg="#38BDF8",
        )
        title_lbl.pack(side=tk.LEFT)

        subtitle_lbl = tk.Label(
            header_frame,
            text=" | Autonomous AI Assistant (Windows 11 + Ubuntu WSL)",
            font=("Segoe UI", 10),
            bg="#0F172A",
            fg="#94A3B8",
        )
        subtitle_lbl.pack(side=tk.LEFT, padx=5, pady=4)

        # Status Badge
        self.status_badge = tk.Label(
            header_frame,
            text="● STANDBY",
            font=("Segoe UI", 9, "bold"),
            bg="#1E293B",
            fg="#38BDF8",
            padx=10,
            pady=4,
            relief=tk.FLAT,
        )
        self.status_badge.pack(side=tk.RIGHT)

        # ── System Health Bar ──────────────────────────────────
        health_frame = tk.Frame(self.root, bg="#1E293B", padx=15, pady=6)
        health_frame.pack(fill=tk.X)

        self.health_lbl = tk.Label(
            health_frame,
            text="⚡ System: Loading telemetry... | 🐧 WSL: Checking...",
            font=("Segoe UI", 9),
            bg="#1E293B",
            fg="#CBD5E1",
        )
        self.health_lbl.pack(side=tk.LEFT)

        refresh_btn = tk.Button(
            health_frame,
            text="🔄 Refresh",
            font=("Segoe UI", 8),
            bg="#334155",
            fg="#FFFFFF",
            relief=tk.FLAT,
            padx=8,
            command=self.update_telemetry,
        )
        refresh_btn.pack(side=tk.RIGHT)

        # ── Main Conversation Log ──────────────────────────────
        chat_frame = tk.Frame(self.root, bg="#0B0F19", padx=20, pady=10)
        chat_frame.pack(fill=tk.BOTH, expand=True)

        self.chat_display = scrolledtext.ScrolledText(
            chat_frame,
            wrap=tk.WORD,
            bg="#0F172A",
            fg="#F8FAFC",
            font=("Consolas", 10),
            insertbackground="#38BDF8",
            selectbackground="#3B82F6",
            relief=tk.FLAT,
            padx=12,
            pady=10,
        )
        self.chat_display.pack(fill=tk.BOTH, expand=True)

        # Tags for formatting
        self.chat_display.tag_configure("user", foreground="#38BDF8", font=("Consolas", 10, "bold"))
        self.chat_display.tag_configure("ram", foreground="#4ADE80", font=("Consolas", 10))
        self.chat_display.tag_configure("system", foreground="#94A3B8", font=("Consolas", 9, "italic"))
        self.chat_display.tag_configure("wsl", foreground="#FB923C", font=("Consolas", 10))

        self.append_message("System", f"RAM online. Always-Listening Active. Ready for command, {config.USER_TITLE}.")

        # ── Input Area ─────────────────────────────────────────
        input_frame = tk.Frame(self.root, bg="#0F172A", padx=20, pady=12)
        input_frame.pack(fill=tk.X)

        self.cmd_entry = tk.Entry(
            input_frame,
            font=("Segoe UI", 11),
            bg="#1E293B",
            fg="#F8FAFC",
            insertbackground="#FFFFFF",
            relief=tk.FLAT,
        )
        self.cmd_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=6, padx=(0, 10))
        self.cmd_entry.bind("<Return>", lambda e: self.send_text_command())

        send_btn = tk.Button(
            input_frame,
            text="Send ↵",
            font=("Segoe UI", 10, "bold"),
            bg="#3B82F6",
            fg="#FFFFFF",
            relief=tk.FLAT,
            padx=14,
            pady=4,
            command=self.send_text_command,
        )
        send_btn.pack(side=tk.LEFT, padx=3)

        voice_btn = tk.Button(
            input_frame,
            text="🎤 Talk",
            font=("Segoe UI", 10, "bold"),
            bg="#8B5CF6",
            fg="#FFFFFF",
            relief=tk.FLAT,
            padx=12,
            pady=4,
            command=self.trigger_voice,
        )
        voice_btn.pack(side=tk.LEFT, padx=3)

        wsl_btn = tk.Button(
            input_frame,
            text="🐧 WSL",
            font=("Segoe UI", 10, "bold"),
            bg="#D97706",
            fg="#FFFFFF",
            relief=tk.FLAT,
            padx=10,
            pady=4,
            command=self.open_wsl_terminal,
        )
        wsl_btn.pack(side=tk.LEFT, padx=3)

        # Initial telemetry update
        self.update_telemetry()

        # Run loop
        self.root.mainloop()

    def hide(self):
        """Hides the window to system tray without terminating the background assistant."""
        with self._lock:
            self.is_open = False
            if self.root:
                try:
                    self.root.after(0, self.root.withdraw)
                except Exception:
                    pass

    def destroy(self):
        """Cleanly destroys the window."""
        with self._lock:
            self.is_open = False
            if self.root:
                try:
                    self.root.after(0, self.root.destroy)
                except Exception:
                    pass
                self.root = None

    def update_status_badge(self, status: str):
        """Updates status badge color and text."""
        if not self.root:
            return
        colors = {
            "STANDBY": ("#1E293B", "#38BDF8"),
            "LISTENING": ("#78350F", "#FDE047"),
            "PROCESSING": ("#581C87", "#C084FC"),
            "SPEAKING": ("#164E63", "#22D3EE"),
            "PAUSED": ("#374151", "#9CA3AF"),
        }
        bg, fg = colors.get(status.upper(), ("#1E293B", "#38BDF8"))
        try:
            self.root.after(0, lambda: self.status_badge.config(text=f"● {status.upper()}", bg=bg, fg=fg) if hasattr(self, 'status_badge') else None)
        except Exception:
            pass

    def update_telemetry(self):
        """Fetches and displays live hardware & WSL status."""
        def _fetch():
            import psutil
            cpu = psutil.cpu_percent(interval=0.2)
            ram = psutil.virtual_memory().percent
            wsl_stat = wsl.get_status()
            wsl_str = f"Running ({wsl_stat.get('default_distro', 'WSL')})" if wsl_stat.get("running") else "Standby"
            text = f"⚡ CPU: {int(cpu)}% | RAM: {int(ram)}% | 🐧 Ubuntu WSL: {wsl_str} | Mode: Always-Listening"
            if self.root:
                try:
                    self.root.after(0, lambda: self.health_lbl.config(text=text) if hasattr(self, 'health_lbl') else None)
                except Exception:
                    pass

        threading.Thread(target=_fetch, daemon=True).start()

    def append_message(self, sender: str, text: str):
        """Appends formatted message to conversation display."""
        if not self.root:
            return
        def _do_append():
            try:
                ts = datetime.datetime.now().strftime("%H:%M:%S")
                tag = sender.lower()
                if tag not in ("user", "ram", "system", "wsl"):
                    tag = "system"

                self.chat_display.insert(tk.END, f"[{ts}] {sender}: ", tag)
                self.chat_display.insert(tk.END, f"{text}\n\n")
                self.chat_display.see(tk.END)
            except Exception:
                pass
        try:
            self.root.after(0, _do_append)
        except Exception:
            pass

    def send_text_command(self):
        """Handles text command entered into the input box."""
        cmd = self.cmd_entry.get().strip()
        if not cmd:
            return
        self.cmd_entry.delete(0, tk.END)
        self.append_message("User", cmd)

        def _worker():
            self.update_status_badge("PROCESSING")
            if self.core:
                self.core.process_command(cmd, is_voice=True)
            else:
                from ai_brain import ask_gemini
                res = ask_gemini(cmd, speak_output=True)
                self.append_message("RAM", res)
            self.update_status_badge("STANDBY")

        threading.Thread(target=_worker, daemon=True).start()

    def trigger_voice(self):
        """Manually triggers voice interaction."""
        if self.core:
            self.core.trigger_voice_turn()

    def open_wsl_terminal(self):
        """Spawns an interactive Ubuntu WSL terminal window."""
        distro = wsl.default_distro
        subprocess.Popen(f"wt.exe -p '{distro}' || wsl.exe -d {distro}", shell=True)
        self.append_message("WSL", f"Launched interactive shell for {distro}.")
