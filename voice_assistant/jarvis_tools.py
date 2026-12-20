"""
J.A.R.V.I.S. Autonomous Tool Execution Subsystem.
Equips J.A.R.V.I.S. with real operating system control: executing shell commands,
file operations, app launching/closing, system control, telemetry, web search,
clipboard management, and note-taking.
"""

import ctypes
import datetime
import os
import subprocess
import time
import urllib.parse
import webbrowser
from pathlib import Path
from typing import Optional

import psutil
from PIL import ImageGrab

import config


def execute_system_command(command: str) -> str:
    """
    Executes a PowerShell or CMD command directly on the host Windows system
    and returns stdout and stderr. Use this to inspect the system, manage files,
    check network, query processes, run scripts, or perform any advanced workstation task.
    """
    try:
        res = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", command],
            capture_output=True,
            text=True,
            timeout=25,
        )
        out = (res.stdout or "").strip()
        err = (res.stderr or "").strip()
        if out and err:
            return f"Output:\n{out}\nNotice:\n{err}"
        elif out:
            return out
        elif err:
            return f"Command executed with note: {err}"
        return "Command executed successfully with no output."
    except subprocess.TimeoutExpired:
        return "Error: Command timed out after 25 seconds."
    except Exception as e:
        return f"Error executing command: {e}"


def open_application_or_site(target: str) -> str:
    """
    Launches any desktop application, file, folder, or website URL.
    Examples: 'chrome', 'notepad', 'code', 'calc', 'taskmgr', 'spotify',
    'https://github.com', or any file/directory path.
    """
    t = target.strip()
    if not t:
        return "Error: No target specified."

    # Web URL
    if t.startswith("http://") or t.startswith("https://") or t.startswith("www."):
        url = t if t.startswith("http") else f"https://{t}"
        webbrowser.open(url)
        return f"Opened website: {url}"

    # Common site aliases
    common_sites = {
        "youtube": "https://youtube.com",
        "google": "https://google.com",
        "github": "https://github.com",
        "reddit": "https://reddit.com",
        "gmail": "https://mail.google.com",
        "chatgpt": "https://chatgpt.com",
        "netflix": "https://netflix.com",
        "whatsapp": "https://web.whatsapp.com",
        "linkedin": "https://linkedin.com",
        "twitter": "https://twitter.com",
        "x": "https://x.com",
        "spotify_web": "https://open.spotify.com",
    }
    t_lower = t.lower()
    if t_lower in common_sites:
        webbrowser.open(common_sites[t_lower])
        return f"Opened {t.capitalize()} in your default browser."

    # Desktop app launcher
    app_aliases = {
        "vs code": "code",
        "vscode": "code",
        "code": "code",
        "notepad": "notepad.exe",
        "calculator": "calc.exe",
        "calc": "calc.exe",
        "terminal": "cmd.exe",
        "cmd": "cmd.exe",
        "powershell": "powershell.exe",
        "explorer": "explorer.exe",
        "file explorer": "explorer.exe",
        "task manager": "taskmgr.exe",
        "taskmgr": "taskmgr.exe",
        "paint": "mspaint.exe",
        "chrome": "start chrome",
        "google chrome": "start chrome",
        "firefox": "start firefox",
        "edge": "start msedge",
        "spotify": "start spotify",
        "discord": "start discord",
        "steam": "start steam",
    }
    cmd_to_run = app_aliases.get(t_lower, t)
    try:
        subprocess.Popen(cmd_to_run, shell=True)
        return f"Initialized and launched: {t}"
    except Exception as e:
        return f"Failed to open {t}: {e}"


def close_application(process_name: str) -> str:
    """
    Closes or terminates a running desktop application or process by name.
    Example: 'notepad', 'chrome', 'code', 'calc', 'vlc'.
    """
    proc_clean = process_name.strip().lower()
    if not proc_clean:
        return "Error: No process name specified."

    # Append .exe if missing
    stem = proc_clean.replace(".exe", "")
    killed = 0
    for p in psutil.process_iter(["pid", "name"]):
        try:
            p_name = p.info["name"].lower()
            if stem in p_name:
                p.terminate()
                killed += 1
        except Exception:
            pass

    if killed > 0:
        return f"Terminated {killed} instance(s) matching '{process_name}'."
    return f"No active processes found matching '{process_name}'."


def manage_file(action: str, path: str, content: str = "") -> str:
    """
    Performs file operations anywhere on the computer.
    action: 'read', 'write', 'create_folder', 'append', 'delete', or 'list'
    path: file or directory path
    content: optional text content to write or append
    """
    try:
        p = Path(os.path.expandvars(os.path.expanduser(path))).resolve()

        if action == "list":
            if not p.exists():
                return f"Directory does not exist: {p}"
            items = list(p.iterdir())[:40]
            dirs = [f"[DIR] {i.name}" for i in items if i.is_dir()]
            files = [f"[FILE] {i.name} ({i.stat().st_size} bytes)" for i in items if i.is_file()]
            return f"Directory contents of {p}:\n" + "\n".join(dirs + files)

        elif action == "read":
            if not p.exists():
                return f"File does not exist: {p}"
            with open(p, "r", encoding="utf-8", errors="replace") as f:
                data = f.read(4000)
            return f"Contents of {p.name}:\n{data}"

        elif action == "write":
            p.parent.mkdir(parents=True, exist_ok=True)
            with open(p, "w", encoding="utf-8") as f:
                f.write(content)
            return f"Successfully wrote {len(content)} characters to {p}."

        elif action == "append":
            p.parent.mkdir(parents=True, exist_ok=True)
            with open(p, "a", encoding="utf-8") as f:
                f.write("\n" + content)
            return f"Successfully appended to {p}."

        elif action == "create_folder":
            p.mkdir(parents=True, exist_ok=True)
            return f"Directory created successfully: {p}"

        elif action == "delete":
            if not p.exists():
                return f"Target does not exist: {p}"
            if p.is_dir():
                import shutil
                shutil.rmtree(p)
                return f"Deleted folder: {p}"
            else:
                p.unlink()
                return f"Deleted file: {p}"

        return f"Unknown file action: {action}"
    except Exception as e:
        return f"File operation '{action}' failed: {e}"


def control_system(action: str, value: str = "") -> str:
    """
    Controls workstation system settings.
    action: 'lock', 'screenshot', 'minimize_all', 'mute', 'unmute',
            'volume_up', 'volume_down', 'set_volume', 'sleep', 'restart', 'shutdown'
    value: optional argument (e.g. volume percentage for set_volume)
    """
    act = action.strip().lower()

    if act == "lock":
        try:
            ctypes.windll.user32.LockWorkStation()
            return "Workstation locked successfully."
        except Exception as e:
            return f"Failed to lock workstation: {e}"

    elif act == "screenshot":
        try:
            ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"jarvis_snapshot_{ts}.png"
            filepath = config.SCREENSHOTS_DIR / filename
            img = ImageGrab.grab()
            img.save(str(filepath))
            return f"Screenshot captured and archived to: {filepath}"
        except Exception as e:
            return f"Failed to capture screen: {e}"

    elif act == "minimize_all":
        try:
            subprocess.run(
                ["powershell", "-Command", "(New-Object -ComObject Shell.Application).MinimizeAll()"],
                capture_output=True,
            )
            return "All windows minimized. Desktop cleared."
        except Exception as e:
            return f"Failed to minimize windows: {e}"

    elif act in ("mute", "unmute", "volume_up", "volume_down", "set_volume"):
        try:
            # Volume via PowerShell SndVol or key simulation
            if act == "mute":
                cmd = "$w = New-Object -ComObject Wscript.Shell; $w.SendKeys([char]173)"
            elif act == "unmute":
                cmd = "$w = New-Object -ComObject Wscript.Shell; $w.SendKeys([char]173)"
            elif act == "volume_up":
                cmd = "$w = New-Object -ComObject Wscript.Shell; 1..5 | % { $w.SendKeys([char]175) }"
            elif act == "volume_down":
                cmd = "$w = New-Object -ComObject Wscript.Shell; 1..5 | % { $w.SendKeys([char]174) }"
            else:
                cmd = "$w = New-Object -ComObject Wscript.Shell; 1..2 | % { $w.SendKeys([char]175) }"
            subprocess.run(["powershell", "-Command", cmd], capture_output=True)
            return f"Audio control executed: {act}"
        except Exception as e:
            return f"Audio control failed: {e}"

    elif act == "sleep":
        os.system("rundll32.exe powrprof.dll,SetSuspendState 0,1,0")
        return "System entering sleep mode."

    elif act == "restart":
        os.system("shutdown /r /t 5")
        return "System reboot initiated in 5 seconds."

    elif act == "shutdown":
        os.system("shutdown /s /t 5")
        return "Workstation shutdown sequence initiated."

    return f"System control action '{action}' not recognized."


def manage_notes(action: str, content: str = "") -> str:
    """
    Saves, reads, or clears notes and memories in J.A.R.V.I.S.'s notes archive.
    action: 'save', 'read', 'clear'
    content: note text to save
    """
    note_file = config.NOTES_DIR / "jarvis_notes.txt"
    act = action.strip().lower()

    if act == "save":
        if not content:
            return "No note content provided."
        ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        entry = f"[{ts}] {content.strip()}\n"
        with open(note_file, "a", encoding="utf-8") as f:
            f.write(entry)
        return f"Note recorded: '{content.strip()}'"

    elif act == "read":
        if not note_file.exists():
            return "Notes archive is currently empty."
        with open(note_file, "r", encoding="utf-8") as f:
            lines = [line.strip() for line in f.readlines() if line.strip()]
        if not lines:
            return "No notes recorded yet."
        recent = lines[-5:]
        return "Recent notes on file:\n" + "\n".join(recent)

    elif act == "clear":
        if note_file.exists():
            note_file.unlink()
        return "Notes archive cleared."

    return f"Unknown note action: {action}"


def get_hardware_telemetry() -> str:
    """
    Retrieves full real-time telemetry: CPU load, per-core stats, RAM usage,
    free disk space across drives, battery power cells, and uptime.
    """
    cpu = int(psutil.cpu_percent(interval=0.3))
    cores = psutil.cpu_count(logical=True)
    ram = psutil.virtual_memory()
    ram_gb = round(ram.used / (1024 ** 3), 1)
    ram_tot = round(ram.total / (1024 ** 3), 1)

    disk = psutil.disk_usage("C:\\")
    disk_free = round(disk.free / (1024 ** 3), 1)
    disk_tot = round(disk.total / (1024 ** 3), 1)

    battery = psutil.sensors_battery()
    if battery:
        bat_str = f"Battery at {int(battery.percent)}% ({'Plugged into AC' if battery.power_plugged else 'Discharging on internal cells'})"
    else:
        bat_str = "Operating on dedicated AC power."

    boot_time = datetime.datetime.fromtimestamp(psutil.boot_time())
    uptime = datetime.datetime.now() - boot_time
    hours, remainder = divmod(int(uptime.total_seconds()), 3600)
    minutes = remainder // 60

    return (
        f"CPU: {cpu}% across {cores} logical cores. "
        f"RAM: {ram_gb}/{ram_tot} GB ({int(ram.percent)}% utilized). "
        f"Disk C: {disk_free} GB free of {disk_tot} GB. "
        f"{bat_str} Uptime: {hours}h {minutes}m."
    )


def search_web_or_wiki(query: str, search_type: str = "google") -> str:
    """
    Performs real-time search on Google or looks up Wikipedia.
    search_type: 'google' or 'wikipedia'
    """
    q = query.strip()
    if not q:
        return "No search query provided."

    if search_type.lower() == "wikipedia":
        try:
            import wikipedia
            summary = wikipedia.summary(q, sentences=3)
            return f"Wikipedia briefing on '{q}':\n{summary}"
        except Exception as e:
            return f"Wikipedia lookup for '{q}' was inconclusive ({e})."

    encoded = urllib.parse.quote_plus(q)
    url = f"https://www.google.com/search?q={encoded}"
    webbrowser.open(url)
    return f"Opened Google Search results for: '{q}'"


def play_youtube(query: str) -> str:
    """
    Directly searches and opens music or video on YouTube.
    Example query: 'AC DC Back in Black', 'Interstellar soundtrack'.
    """
    q = query.strip() or "AC DC Thunderstruck"
    encoded = urllib.parse.quote_plus(q)
    url = f"https://www.youtube.com/results?search_query={encoded}"
    webbrowser.open(url)
    return f"Streaming '{q}' on YouTube."


def clipboard_action(action: str, text: str = "") -> str:
    """
    Reads from or writes to the Windows clipboard.
    action: 'get' to read clipboard, 'set' to copy text to clipboard.
    """
    act = action.strip().lower()
    if act == "get":
        try:
            res = subprocess.run(["powershell", "-Command", "Get-Clipboard"], capture_output=True, text=True)
            content = (res.stdout or "").strip()
            return f"Clipboard contents: {content}" if content else "Clipboard is currently empty."
        except Exception as e:
            return f"Failed to read clipboard: {e}"
    elif act == "set":
        try:
            escaped = text.replace("'", "''")
            subprocess.run(["powershell", "-Command", f"Set-Clipboard -Value '{escaped}'"], capture_output=True)
            return f"Copied to clipboard: '{text[:80]}...'"
        except Exception as e:
            return f"Failed to write to clipboard: {e}"
    return f"Unknown clipboard action: {action}"


# Registry of all autonomous tools available to J.A.R.V.I.S.
JARVIS_TOOLS = [
    execute_system_command,
    open_application_or_site,
    close_application,
    manage_file,
    control_system,
    manage_notes,
    get_hardware_telemetry,
    search_web_or_wiki,
    play_youtube,
    clipboard_action,
]
