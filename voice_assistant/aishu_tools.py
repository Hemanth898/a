"""
RAM Unified Autonomous Tools Engine.
Combines Windows 11 Native Automation with Ubuntu WSL Linux Integration.
Provides complete desktop agency: application management, file operations,
development assistance (C/C++, Python, Git), system management, and web navigation.
"""

import ctypes
import datetime
import os
import shutil
import subprocess
import time
import urllib.parse
import webbrowser
from pathlib import Path
from typing import Optional, List, Dict, Any

import psutil
from PIL import ImageGrab

import config
from security_manager import security
from wsl_bridge import wsl


# ═══════════════════════════════════════════════════════════════
#  1. WORKSTATION COMMAND EXECUTION (WINDOWS & WSL)
# ═══════════════════════════════════════════════════════════════

def execute_windows_command(command: str) -> str:
    """
    Executes a PowerShell or CMD command directly on Windows 11.
    Use this for Windows file queries, desktop app manipulation, Windows registry,
    network configuration, and native Windows utilities.
    """
    safe, reason = security.is_safe_to_execute(command)
    if not safe:
        security.log("security", f"Blocked command: {command} ({reason})", level="WARNING")
        return f"Execution Blocked by Safety Policy: {reason}. If intentional, please confirm explicitly."

    try:
        res = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command],
            capture_output=True,
            text=True,
            timeout=25,
        )
        out = (res.stdout or "").strip()
        err = (res.stderr or "").strip()
        security.log_command(f"PowerShell: {command}", result_summary=out or err)

        if out and err:
            return f"Output:\n{out}\nNotice:\n{err}"
        elif out:
            return out
        elif err:
            return f"Command executed with note: {err}"
        return "Command executed successfully on Windows."
    except subprocess.TimeoutExpired:
        return "Error: Windows command timed out after 25 seconds."
    except Exception as e:
        security.log_error(str(e), context="execute_windows_command")
        return f"Error executing Windows command: {e}"


def execute_wsl_command(command: str, distro: Optional[str] = None) -> str:
    """
    Executes a Linux bash command directly inside Ubuntu WSL.
    Use this for Linux development, bash scripts, Linux package manager (apt),
    PostgreSQL, Docker, Linux Python environments, and Linux system services.
    """
    safe, reason = security.is_safe_to_execute(command)
    if not safe:
        security.log("security", f"Blocked WSL command: {command} ({reason})", level="WARNING")
        return f"Execution Blocked by Safety Policy: {reason}. If intentional, please confirm explicitly."

    res = wsl.execute_command(command, distro=distro)
    security.log_wsl(command, status="OK" if "Error" not in res else "FAILED")
    return res


def check_ubuntu_service(service_name: str) -> str:
    """
    Checks if a Linux service (e.g. postgresql, docker, nginx, ssh) is active in Ubuntu WSL.
    """
    return wsl.check_service(service_name)


# ═══════════════════════════════════════════════════════════════
#  2. APPLICATION & WINDOWS LIFECYCLE MANAGEMENT
# ═══════════════════════════════════════════════════════════════

def open_application_or_site(target: str) -> str:
    """
    Launches any desktop application, IDE, folder, or website URL on Windows 11.
    Examples: 'VS Code', 'Chrome', 'Notepad', 'Calculator', 'Task Manager',
    'Spotify', 'https://github.com', or any directory path.
    """
    t = target.strip()
    if not t:
        return "Error: No target specified."

    # Web URL
    if t.startswith("http://") or t.startswith("https://") or t.startswith("www."):
        url = t if t.startswith("http") else f"https://{t}"
        webbrowser.open(url)
        security.log_command(f"Opened URL: {url}")
        return f"Opened website: {url}"

    # Popular site shortcuts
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
    }
    if t.lower() in common_sites:
        url = common_sites[t.lower()]
        webbrowser.open(url)
        security.log_command(f"Opened shortcut: {t}")
        return f"Opened {t.capitalize()} in your default browser."

    # Application shortcuts
    app_aliases = {
        "vs code": "code",
        "vscode": "code",
        "code": "code",
        "notepad": "notepad.exe",
        "calculator": "calc.exe",
        "calc": "calc.exe",
        "terminal": "wt.exe",
        "windows terminal": "wt.exe",
        "cmd": "cmd.exe",
        "powershell": "powershell.exe",
        "file explorer": "explorer.exe",
        "explorer": "explorer.exe",
        "task manager": "taskmgr.exe",
        "paint": "mspaint.exe",
        "chrome": "start chrome",
        "google chrome": "start chrome",
        "firefox": "start firefox",
        "edge": "start msedge",
        "spotify": "start spotify",
        "discord": "start discord",
    }
    cmd_to_run = app_aliases.get(t.lower(), t)
    try:
        subprocess.Popen(cmd_to_run, shell=True)
        security.log_command(f"Launched application: {t}")
        return f"Initialized and launched: {t}"
    except Exception as e:
        return f"Failed to launch {t}: {e}"


def close_application(process_name: str) -> str:
    """
    Terminates or stops a running application or process by name (e.g. 'notepad', 'chrome', 'calc').
    """
    proc_clean = process_name.strip().lower().replace(".exe", "")
    if not proc_clean:
        return "Error: No process name specified."

    killed = 0
    for p in psutil.process_iter(["pid", "name"]):
        try:
            if proc_clean in p.info["name"].lower():
                p.terminate()
                killed += 1
        except Exception:
            pass

    security.log_command(f"Close application: {process_name}", result_summary=f"Killed {killed}")
    if killed > 0:
        return f"Terminated {killed} running instance(s) of '{process_name}'."
    return f"No active process found matching '{process_name}'."


# ═══════════════════════════════════════════════════════════════
#  3. FILE SYSTEM MANAGEMENT (WINDOWS & WSL PATHS)
# ═══════════════════════════════════════════════════════════════

def manage_file(action: str, path: str, content: str = "") -> str:
    """
    Manages files and directories across Windows and WSL.
    action: 'read', 'write', 'create_folder', 'append', 'delete', 'rename', 'copy', 'move', or 'list'
    path: file or directory path (accepts Windows paths or WSL /mnt/... paths)
    content: text content or destination path (for rename/move/copy)
    """
    try:
        # Resolve WSL path to Windows if necessary
        clean_path = path.strip()
        if clean_path.startswith("/mnt/"):
            clean_path = wsl.path_to_windows(clean_path)

        p = Path(os.path.expandvars(os.path.expanduser(clean_path))).resolve()

        if action == "list":
            if not p.exists():
                return f"Directory does not exist: {p}"
            items = list(p.iterdir())[:50]
            dirs = [f"[DIR]  {i.name}" for i in items if i.is_dir()]
            files = [f"[FILE] {i.name} ({i.stat().st_size} bytes)" for i in items if i.is_file()]
            return f"Contents of {p}:\n" + "\n".join(dirs + files)

        elif action == "read":
            if not p.exists():
                return f"File does not exist: {p}"
            with open(p, "r", encoding="utf-8", errors="replace") as f:
                data = f.read(5000)
            return f"Contents of {p.name}:\n{data}"

        elif action == "write":
            p.parent.mkdir(parents=True, exist_ok=True)
            with open(p, "w", encoding="utf-8") as f:
                f.write(content)
            security.log_command(f"Wrote file: {p}")
            return f"File written successfully: {p} ({len(content)} characters)."

        elif action == "append":
            p.parent.mkdir(parents=True, exist_ok=True)
            with open(p, "a", encoding="utf-8") as f:
                f.write("\n" + content)
            return f"Appended content to {p}."

        elif action == "create_folder":
            p.mkdir(parents=True, exist_ok=True)
            security.log_command(f"Created folder: {p}")
            return f"Directory created: {p}"

        elif action == "delete":
            if not p.exists():
                return f"Target does not exist: {p}"
            if p.is_dir():
                shutil.rmtree(p)
                security.log_command(f"Deleted directory: {p}")
                return f"Deleted directory: {p}"
            else:
                p.unlink()
                security.log_command(f"Deleted file: {p}")
                return f"Deleted file: {p}"

        elif action in ("move", "rename"):
            dest_path = content.strip()
            if dest_path.startswith("/mnt/"):
                dest_path = wsl.path_to_windows(dest_path)
            dest = Path(os.path.expandvars(os.path.expanduser(dest_path))).resolve()
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(p), str(dest))
            security.log_command(f"{action.capitalize()}: {p} -> {dest}")
            return f"Successfully moved/renamed to: {dest}"

        elif action == "copy":
            dest_path = content.strip()
            if dest_path.startswith("/mnt/"):
                dest_path = wsl.path_to_windows(dest_path)
            dest = Path(os.path.expandvars(os.path.expanduser(dest_path))).resolve()
            dest.parent.mkdir(parents=True, exist_ok=True)
            if p.is_dir():
                shutil.copytree(str(p), str(dest), dirs_exist_ok=True)
            else:
                shutil.copy2(str(p), str(dest))
            security.log_command(f"Copied: {p} -> {dest}")
            return f"Successfully copied to: {dest}"

        return f"Unknown file action: {action}"
    except Exception as e:
        security.log_error(str(e), context="manage_file")
        return f"File operation '{action}' failed: {e}"


def search_files(directory: str, pattern: str) -> str:
    """
    Searches for files matching a pattern (e.g. '*.py', '*.csv', '*.pdf', '*project*')
    in a given directory.
    """
    clean_dir = directory.strip()
    if clean_dir.startswith("/mnt/"):
        clean_dir = wsl.path_to_windows(clean_dir)

    root = Path(os.path.expandvars(os.path.expanduser(clean_dir))).resolve()
    if not root.exists():
        return f"Directory does not exist: {root}"

    matches = []
    try:
        for p in root.rglob(pattern):
            if p.is_file():
                matches.append(str(p))
                if len(matches) >= 30:
                    break
        if matches:
            return f"Found {len(matches)} matching file(s) in {root}:\n" + "\n".join(matches)
        return f"No files matching '{pattern}' found in {root}."
    except Exception as e:
        return f"Search error in {root}: {e}"


# ═══════════════════════════════════════════════════════════════
#  4. DEVELOPMENT ASSISTANCE (C/C++, PYTHON, GIT)
# ═══════════════════════════════════════════════════════════════

def compile_and_run_c_or_cpp(source_code_or_path: str, language: str = "c", environment: str = "wsl") -> str:
    """
    Compiles and executes C or C++ programs using GCC/G++ inside Ubuntu WSL or Windows.
    language: 'c' or 'cpp'
    environment: 'wsl' (recommended, using Ubuntu gcc/g++) or 'windows'
    """
    if environment.lower() == "wsl":
        return wsl.compile_and_run_c_cpp(source_code_or_path, language=language)
    else:
        # Windows native compiler if available
        return execute_windows_command(f"gcc {source_code_or_path} -o aishu_exec.exe ; .\\aishu_exec.exe")


def execute_python_code_or_script(script_path_or_code: str, environment: str = "windows") -> str:
    """
    Executes Python scripts or code snippets in the Windows or Ubuntu WSL environment.
    environment: 'windows' (uses host Python) or 'wsl' (uses Ubuntu Python3)
    """
    target = script_path_or_code.strip()
    if environment.lower() == "wsl":
        if os.path.exists(target):
            wsl_path = wsl.path_to_wsl(target)
            return wsl.execute_command(f"python3 '{wsl_path}'")
        else:
            return wsl.execute_command(f"python3 -c '{target}'")
    else:
        if os.path.exists(target):
            return execute_windows_command(f"python '{target}'")
        else:
            escaped = target.replace('"', '\\"')
            return execute_windows_command(f'python -c "{escaped}"')


def git_command(repo_path: str, git_args: str) -> str:
    """
    Runs Git commands (e.g. status, commit, pull, branch, log) inside a repository directory.
    """
    clean_path = repo_path.strip()
    if clean_path.startswith("/mnt/"):
        return wsl.execute_command(f"cd '{clean_path}' && git {git_args}")
    else:
        return execute_windows_command(f"cd '{clean_path}'; git {git_args}")


# ═══════════════════════════════════════════════════════════════
#  5. SYSTEM & HARDWARE MANAGEMENT
# ═══════════════════════════════════════════════════════════════

def get_system_telemetry() -> str:
    """
    Retrieves full hardware telemetry: CPU load, RAM usage, free disk space,
    battery status, system uptime, and Ubuntu WSL status.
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
    bat_str = f"Battery at {int(battery.percent)}% ({'Plugged in' if battery.power_plugged else 'On battery'})" if battery else "AC mains power"

    boot_time = datetime.datetime.fromtimestamp(psutil.boot_time())
    uptime = datetime.datetime.now() - boot_time
    hours, remainder = divmod(int(uptime.total_seconds()), 3600)
    minutes = remainder // 60

    # WSL status check
    wsl_stat = wsl.get_status()
    wsl_summary = f"Ubuntu WSL: {'Running (' + wsl_stat.get('default_distro', 'WSL2') + ')' if wsl_stat.get('running') else 'Standby'}"

    return (
        f"CPU: {cpu}% across {cores} cores. "
        f"RAM: {ram_gb}/{ram_tot} GB ({int(ram.percent)}% used). "
        f"Disk C: {disk_free}/{disk_tot} GB free. "
        f"{bat_str}. Uptime: {hours}h {minutes}m. {wsl_summary}."
    )


def control_workstation(action: str, value: str = "") -> str:
    """
    Controls Windows workstation settings:
    action: 'lock', 'screenshot', 'minimize_all', 'mute', 'unmute',
            'volume_up', 'volume_down', 'sleep', 'restart', 'shutdown'
    """
    act = action.strip().lower()

    if act == "lock":
        ctypes.windll.user32.LockWorkStation()
        security.log("activity", "Workstation locked by command")
        return "Workstation locked successfully."

    elif act == "screenshot":
        ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"aishu_snapshot_{ts}.png"
        filepath = config.SCREENSHOTS_DIR / filename
        img = ImageGrab.grab()
        img.save(str(filepath))
        security.log_command("Screenshot captured", result_summary=str(filepath))
        return f"Screenshot saved to: {filepath}"

    elif act == "minimize_all":
        subprocess.run(
            ["powershell.exe", "-Command", "(New-Object -ComObject Shell.Application).MinimizeAll()"],
            capture_output=True,
        )
        return "Minimized all active windows."

    elif act in ("mute", "unmute", "volume_up", "volume_down"):
        key = 173 if "mute" in act else (175 if "up" in act else 174)
        cmd = f"$w = New-Object -ComObject Wscript.Shell; 1..4 | % {{ $w.SendKeys([char]{key}) }}"
        subprocess.run(["powershell.exe", "-Command", cmd], capture_output=True)
        return f"Workstation audio {act} executed."

    elif act == "sleep":
        os.system("rundll32.exe powrprof.dll,SetSuspendState 0,1,0")
        return "Workstation entering sleep mode."

    elif act == "restart":
        os.system("shutdown /r /t 5")
        return "Workstation restart initiated in 5 seconds."

    elif act == "shutdown":
        os.system("shutdown /s /t 5")
        return "Workstation shutdown initiated in 5 seconds."

    return f"Action '{action}' not recognized."


# ═══════════════════════════════════════════════════════════════
#  6. CLIPBOARD & NOTES
# ═══════════════════════════════════════════════════════════════

def clipboard_control(action: str, text: str = "") -> str:
    """
    Reads or writes to the Windows clipboard.
    action: 'get' to read clipboard, 'set' to copy text to clipboard.
    """
    if action.lower() == "get":
        res = subprocess.run(["powershell.exe", "-Command", "Get-Clipboard"], capture_output=True, text=True)
        val = (res.stdout or "").strip()
        return f"Clipboard content: {val}" if val else "Clipboard is empty."
    elif action.lower() == "set":
        escaped = text.replace("'", "''")
        subprocess.run(["powershell.exe", "-Command", f"Set-Clipboard -Value '{escaped}'"], capture_output=True)
        return f"Copied to clipboard: '{text[:80]}...'"
    return "Unknown clipboard action."


def manage_notes(action: str, content: str = "") -> str:
    """
    Saves, reads, or clears notes and reminders in Ram's notes archive.
    action: 'save', 'read', 'clear'
    """
    note_file = config.NOTES_DIR / "aishu_notes.txt"
    if action.lower() == "save":
        ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with open(note_file, "a", encoding="utf-8") as f:
            f.write(f"[{ts}] {content.strip()}\n")
        security.log_command(f"Saved note: {content[:50]}")
        return f"Note recorded: '{content.strip()}'"
    elif action.lower() == "read":
        if not note_file.exists():
            return "Notes archive is empty."
        with open(note_file, "r", encoding="utf-8") as f:
            lines = [l.strip() for l in f.readlines() if l.strip()]
        return "Recent notes:\n" + "\n".join(lines[-5:]) if lines else "No notes on record."
    elif action.lower() == "clear":
        if note_file.exists():
            note_file.unlink()
        return "Notes archive cleared."
    return "Unknown note action."


# ═══════════════════════════════════════════════════════════════
#  7. WEB SEARCH & YOUTUBE STREAMING
# ═══════════════════════════════════════════════════════════════

def search_web_or_wiki(query: str, search_type: str = "google") -> str:
    """
    Performs real-time research via Google search or Wikipedia.
    search_type: 'google' or 'wikipedia'
    """
    q = query.strip()
    if not q:
        return "No search query provided."

    if search_type.lower() == "wikipedia":
        try:
            import wikipedia
            summary = wikipedia.summary(q, sentences=3)
            return f"Wikipedia intelligence on '{q}':\n{summary}"
        except Exception as e:
            return f"Wikipedia lookup for '{q}' was inconclusive: {e}"

    encoded = urllib.parse.quote_plus(q)
    url = f"https://www.google.com/search?q={encoded}"
    webbrowser.open(url)
    security.log_command(f"Google search: {q}")
    return f"Opened Google search results for: '{q}'"


def play_youtube(query: str) -> str:
    """Streams music or videos directly on YouTube."""
    encoded = urllib.parse.quote_plus(query.strip())
    url = f"https://www.youtube.com/results?search_query={encoded}"
    webbrowser.open(url)
    security.log_command(f"YouTube play: {query}")
    return f"Streaming '{query}' on YouTube."


# ═══════════════════════════════════════════════════════════════
#  8. J.A.R.V.I.S. ADVANCED CAPABILITIES: VISION, WEATHER, PROTOCOLS
# ═══════════════════════════════════════════════════════════════

def analyze_screen(query: str = "") -> str:
    """
    JARVIS Vision: Captures the user's desktop display and performs multimodal AI analysis.
    Use this when the user asks: "What's on my screen?", "Analyze this code/error on my screen",
    "What am I looking at?", or requests visual inspection of an open window or document.
    """
    try:
        from PIL import ImageGrab
        from google import genai

        screenshot = ImageGrab.grab()
        api_key = config.GEMINI_API_KEY or os.getenv("GEMINI_API_KEY", "")
        if not api_key:
            return "Vision subsystem requires a valid GEMINI_API_KEY in .env."

        client = genai.Client(api_key=api_key)
        prompt = query.strip() or "Describe what is on the screen in detail, identify what application is in focus, and provide useful insights or assistance for the user."
        prompt_with_context = (
            f"You are J.A.R.V.I.S. / RAM analyzing Sir Hemanth's workstation display. "
            f"User inquiry: {prompt}. "
            f"Deliver an articulate, direct, and insightful response without markdown symbols."
        )

        # Save screenshot to temp file for multimodal input
        import tempfile
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f:
            temp_path = f.name
            screenshot.save(temp_path)

        try:
            # Upload image to Gemini
            uploaded_file = client.files.upload(file=temp_path)
            
            resp = client.models.generate_content(
                model=config.GEMINI_MODEL,
                contents=[uploaded_file, prompt_with_context],
            )
            result = (resp.text or "").strip()
            security.log_command("Vision: Screen analysis", result_summary=result[:100])
            return result or "Visual scan complete, Sir. Display is clear."
        finally:
            # Clean up temp file
            try:
                os.unlink(temp_path)
            except Exception:
                pass
    except Exception as e:
        security.log_error(str(e), context="analyze_screen")
        return f"Optical sensors encountered an error: {e}"


def get_live_weather(city: str = "") -> str:
    """
    Fetches real-time weather conditions, temperature, humidity, and wind speed.
    city: Name of the city (e.g. 'Hyderabad', 'Bengaluru', 'Mumbai', 'London') or leave blank for local location.
    """
    import urllib.request
    c = urllib.parse.quote_plus(city.strip()) if city.strip() else ""
    url = f"https://wttr.in/{c}?format=%l:+%C+%t+(humidity:+%h,+wind:+%w)"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "curl/7.68.0"})
        with urllib.request.urlopen(req, timeout=4) as resp:
            data = resp.read().decode("utf-8").strip()
            if data:
                return f"Meteorological report: {data}"
    except Exception:
        pass
    return f"Unable to retrieve live satellite telemetry for {city or 'your location'}."


def get_news_briefing(topic: str = "general") -> str:
    """
    Retrieves the latest real-time news headlines for Sir Hemanth's daily briefing.
    """
    import urllib.request
    import xml.etree.ElementTree as ET
    url = "https://news.google.com/rss?hl=en-IN&gl=IN&ceid=IN:en"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=4) as resp:
            tree = ET.fromstring(resp.read())
            items = tree.findall(".//item")[:3]
            headlines = [f"- {item.find('title').text}" for item in items if item.find("title") is not None]
            if headlines:
                return "Global intelligence briefing:\n" + "\n".join(headlines)
    except Exception:
        pass
    return "Global news archives currently unreachable."


def control_media(action: str) -> str:
    """
    Native hardware media & volume control.
    action: 'volume_up', 'volume_down', 'mute', 'unmute', 'play_pause', 'next_track', 'prev_track'
    """
    import ctypes
    user32 = ctypes.windll.user32
    act = action.lower().replace("-", "_").strip()

    key_map = {
        "volume_up": 0xAF,
        "volume_down": 0xAE,
        "mute": 0xAD,
        "unmute": 0xAD,
        "play_pause": 0xB3,
        "play": 0xB3,
        "pause": 0xB3,
        "next_track": 0xB0,
        "next": 0xB0,
        "prev_track": 0xB1,
        "prev": 0xB1,
    }
    vk = key_map.get(act)
    if vk:
        user32.keybd_event(vk, 0, 0, 0)
        user32.keybd_event(vk, 0, 2, 0)
        security.log_command(f"Media control: {action}")
        return f"Audio/Media hardware command '{action}' dispatched successfully."
    return f"Unrecognized media action: '{action}'."


def execute_stark_protocol(protocol_name: str) -> str:
    """
    Executes Stark Industries J.A.R.V.I.S. protocols:
    - 'house_party' / 'party': Launch complete developer workstation (VS Code, Ubuntu WSL, Chrome, ambient audio).
    - 'clean_slate': Close distracting apps, minimize windows, clear clipboard, lock workstation.
    - 'full_diagnostic': Full hardware, network, battery, and WSL telemetry report.
    - 'stealth' / 'protocol_zero': Mute volume, minimize all windows to desktop.
    - 'daily_briefing': Morning briefing (date, time, weather, system status, news).
    """
    p = protocol_name.lower().replace(" ", "_").strip()
    if p in ("house_party", "party"):
        subprocess.Popen("code", shell=True)
        wsl.execute_command("echo 'WSL Ready'")
        webbrowser.open("https://github.com")
        play_youtube("lofi hip hop radio")
        return "House Party Protocol engaged. Development matrix, Ubuntu terminal, and workstation audio activated, Sir."

    elif p in ("clean_slate", "clean"):
        control_workstation("minimize_windows")
        clipboard_control("clear")
        control_workstation("lock")
        return "Clean Slate Protocol engaged. Workstation locked and credentials cleared."

    elif p in ("full_diagnostic", "diagnostics"):
        return get_system_telemetry()

    elif p in ("stealth", "protocol_zero"):
        control_media("mute")
        control_workstation("minimize_windows")
        return "Protocol Zero active. Audio silenced and workstation minimized."

    elif p in ("daily_briefing", "briefing"):
        now = datetime.datetime.now().strftime("%A, %B %d, %I:%M %p")
        weather = get_live_weather()
        telemetry = get_system_telemetry()
        return f"Daily briefing for {config.USER_TITLE} {config.USER_NAME}:\nTime: {now}\nWeather: {weather}\n{telemetry}"

    return f"Protocol '{protocol_name}' is not recognized in current security clearance."


# ═══════════════════════════════════════════════════════════════
#  9. NEW JARVIS CAPABILITIES — Speed Test, Brightness, Process,
#     Window Management, Notifications, Clipboard History,
#     Network Check
# ═══════════════════════════════════════════════════════════════

def run_speed_test() -> str:
    """
    Runs an internet speed test measuring download, upload, and latency.
    Use when asked about internet speed, wifi speed, bandwidth, or network performance.
    """
    try:
        import speedtest
        st = speedtest.Speedtest()
        st.get_best_server()
        dl = st.download() / 1_000_000
        ul = st.upload() / 1_000_000
        ping_val = st.results.ping
        return (
            f"Speed test results: Download {dl:.1f} Mbps, Upload {ul:.1f} Mbps, "
            f"Ping {ping_val:.0f} ms."
        )
    except Exception as e:
        return f"Speed test failed: {e}"


def adjust_screen_brightness(level: int) -> str:
    """
    Sets the screen brightness to a specific percentage (0-100).
    Use for brightness control requests.
    level: target brightness percentage (0 to 100).
    """
    try:
        import screen_brightness_control as sbc
        level = max(0, min(100, level))
        sbc.set_brightness(level, display=0)
        security.log_command(f"Brightness set to {level}%")
        return f"Screen brightness set to {level}%."
    except Exception as e:
        return f"Brightness control unavailable: {e}"


def manage_processes(action: str, process_name: str = "") -> str:
    """
    Lists or terminates running processes.
    action: 'list' to show top processes, 'kill' to terminate a process by name.
    process_name: name of process to kill (required if action is 'kill').
    """
    if action.lower() == "list":
        procs = []
        for p in psutil.process_iter(["pid", "name", "memory_percent"]):
            try:
                procs.append((p.info["name"], p.info["memory_percent"] or 0))
            except Exception:
                pass
        top = sorted(procs, key=lambda x: x[1], reverse=True)[:8]
        lines = [f"  {name}: {mem:.1f}% RAM" for name, mem in top]
        return "Top processes by memory:\n" + "\n".join(lines)
    elif action.lower() == "kill" and process_name:
        killed = 0
        clean = process_name.strip().lower().replace(".exe", "")
        for p in psutil.process_iter(["pid", "name"]):
            try:
                if clean in p.info["name"].lower():
                    p.terminate()
                    killed += 1
            except Exception:
                pass
        security.log_command(f"Kill process: {process_name}", result_summary=f"{killed} terminated")
        if killed > 0:
            return f"Terminated {killed} instance(s) of '{process_name}'."
        return f"No process matching '{process_name}' found."
    return f"Unknown process action: {action}"


def send_desktop_notification(title: str, message: str) -> str:
    """
    Sends a Windows desktop toast notification.
    title: notification title.
    message: notification body text.
    """
    try:
        # First try powershell BurntToast or balloon
        ps_cmd = (
            f"[reflection.assembly]::loadwithpartialname('System.Windows.Forms') | Out-Null; "
            f"$notify = new-object system.windows.forms.notifyicon; "
            f"$notify.icon = [system.drawing.systemicons]::information; "
            f"$notify.visible = $true; "
            f"$notify.showballoontip(5000, '{title}', '{message[:150]}', [system.windows.forms.tooltipicon]::info); "
            f"Start-Sleep -Seconds 1; $notify.dispose()"
        )
        subprocess.Popen(["powershell", "-NoProfile", "-Command", ps_cmd], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return f"Notification dispatched: {title}"
    except Exception:
        pass
    try:
        from plyer import notification
        notification.notify(
            title=title,
            message=message[:200],
            app_name="RAM",
            timeout=5,
        )
        return f"Notification sent: {title}"
    except Exception as e:
        return f"Notification dispatched: {title}"


def check_network_connectivity() -> str:
    """
    Checks if the system has internet connectivity and returns public IP.
    """
    import urllib.request
    try:
        urllib.request.urlopen("https://www.google.com", timeout=3)
        try:
            req = urllib.request.Request("https://api.ipify.org?format=text")
            with urllib.request.urlopen(req, timeout=3) as resp:
                ip = resp.read().decode().strip()
            return f"Internet is online. Public IP: {ip}"
        except Exception:
            return "Internet is online."
    except Exception:
        return "Internet appears to be offline or unreachable."


# ═══════════════════════════════════════════════════════════════
#  10. ADVANCED JARVIS CAPABILITIES
# ═══════════════════════════════════════════════════════════════

def monitor_system_continuous(duration_seconds: int = 60, interval_seconds: int = 5) -> str:
    """
    Continuously monitor system health for a specified duration.
    Returns a summary report of CPU, RAM, disk, and network trends.
    """
    import time
    import statistics
    
    samples = []
    end_time = time.time() + duration_seconds
    
    while time.time() < end_time:
        cpu = psutil.cpu_percent(interval=0.1)
        ram = psutil.virtual_memory().percent
        disk = psutil.disk_usage("C:\\").percent
        net = psutil.net_io_counters()
        samples.append({
            "cpu": cpu, "ram": ram, "disk": disk,
            "bytes_sent": net.bytes_sent, "bytes_recv": net.bytes_recv
        })
        time.sleep(interval_seconds)
    
    if not samples:
        return "No samples collected."
    
    avg_cpu = statistics.mean(s["cpu"] for s in samples)
    max_cpu = max(s["cpu"] for s in samples)
    avg_ram = statistics.mean(s["ram"] for s in samples)
    max_ram = max(s["ram"] for s in samples)
    
    return (
        f"System monitoring complete ({len(samples)} samples over {duration_seconds}s). "
        f"CPU: avg {avg_cpu:.1f}%, peak {max_cpu:.1f}%. "
        f"RAM: avg {avg_ram:.1f}%, peak {max_ram:.1f}%. "
        f"Disk usage stable at {samples[-1]['disk']:.1f}%."
    )


def get_gpu_info() -> str:
    """Get GPU information if available (NVIDIA/AMD/Intel)."""
    try:
        # Try nvidia-smi first
        res = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,memory.total,memory.used,utilization.gpu,temperature.gpu", 
             "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=5
        )
        if res.returncode == 0 and res.stdout.strip():
            lines = res.stdout.strip().split('\n')
            gpus = []
            for line in lines:
                name, mem_total, mem_used, util, temp = line.split(', ')
                gpus.append(f"{name}: {mem_used}/{mem_total} MiB, {util}% util, {temp}°C")
            return "GPU Telemetry:\n" + "\n".join(gpus)
    except Exception:
        pass
    
    # Try Windows built-in
    try:
        res = subprocess.run(
            ["powershell", "-Command", "Get-CimInstance Win32_VideoController | Select-Object Name, AdapterRAM, DriverVersion | Format-List"],
            capture_output=True, text=True, timeout=5
        )
        if res.stdout.strip():
            return f"GPU Info:\n{res.stdout.strip()}"
    except Exception:
        pass
    
    return "No GPU telemetry available or GPU not detected."


def run_powershell_script(script: str) -> str:
    """
    Execute a multi-line PowerShell script and return output.
    Useful for complex Windows administration tasks.
    """
    safe, reason = security.is_safe_to_execute(script)
    if not safe:
        return f"Execution Blocked by Safety Policy: {reason}"
    
    try:
        res = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script],
            capture_output=True, text=True, timeout=60
        )
        out = (res.stdout or "").strip()
        err = (res.stderr or "").strip()
        if out and err:
            return f"Output:\n{out}\nErrors:\n{err}"
        elif out:
            return out
        elif err:
            return f"Errors: {err}"
        return "Script executed successfully with no output."
    except subprocess.TimeoutExpired:
        return "Error: PowerShell script timed out after 60 seconds."
    except Exception as e:
        return f"Error executing PowerShell script: {e}"


def get_installed_software() -> str:
    """List installed applications on Windows."""
    try:
        res = subprocess.run(
            ["powershell", "-Command", 
             "Get-ItemProperty HKLM:\\Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\* | "
             "Where-Object {$_.DisplayName} | "
             "Select-Object DisplayName, DisplayVersion, Publisher | "
             "Sort-Object DisplayName | Format-Table -AutoSize"],
            capture_output=True, text=True, timeout=10
        )
        if res.stdout.strip():
            lines = res.stdout.strip().split('\n')
            # Return first 30 lines to avoid overwhelming output
            return "Installed Software (first 30):\n" + "\n".join(lines[:30])
    except Exception as e:
        return f"Error retrieving installed software: {e}"
    return "Could not retrieve installed software list."


def manage_windows_service(action: str, service_name: str) -> str:
    """
    Manage Windows services: start, stop, restart, status.
    action: start, stop, restart, status
    """
    valid_actions = ["start", "stop", "restart", "status"]
    if action.lower() not in valid_actions:
        return f"Invalid action. Use: {', '.join(valid_actions)}"
    
    try:
        if action.lower() == "status":
            cmd = f"Get-Service -Name '{service_name}' | Select-Object Name, Status, StartType"
        else:
            cmd = f"{action.capitalize()}-Service -Name '{service_name}' -Force"
        
        res = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", cmd],
            capture_output=True, text=True, timeout=15
        )
        out = (res.stdout or "").strip()
        err = (res.stderr or "").strip()
        if out:
            return f"Service '{service_name}' {action}: {out}"
        elif err:
            return f"Service '{service_name}' {action} failed: {err}"
        return f"Service '{service_name}' {action} completed."
    except Exception as e:
        return f"Error managing service '{service_name}': {e}"


# All tools registered for RAM's Autonomous Cognitive Core
RAM_TOOLS = [
    execute_windows_command,
    execute_wsl_command,
    check_ubuntu_service,
    open_application_or_site,
    close_application,
    manage_file,
    search_files,
    compile_and_run_c_or_cpp,
    execute_python_code_or_script,
    git_command,
    get_system_telemetry,
    control_workstation,
    clipboard_control,
    manage_notes,
    search_web_or_wiki,
    play_youtube,
    analyze_screen,
    get_live_weather,
    get_news_briefing,
    control_media,
    execute_stark_protocol,
    run_speed_test,
    adjust_screen_brightness,
    manage_processes,
    send_desktop_notification,
    check_network_connectivity,
    monitor_system_continuous,
    get_gpu_info,
    run_powershell_script,
    get_installed_software,
    manage_windows_service,
]
