"""
RAM Command & Automation Subsystem — Mark IX.
Full suite: diagnostics, security, media, apps, weather, news, jokes,
reminders, notes, math, Wikipedia, system control, speed test,
brightness, clipboard, notifications, process management, window snapping,
and Stark persona protocols.

ALL paths return a consistent 3-tuple: (handled, should_continue, message).
"""

import ctypes
import datetime
import math
import os
import random
import re
import subprocess
import time
import threading
import urllib.parse
import urllib.request
import webbrowser
from pathlib import Path
from typing import Tuple

import psutil
from PIL import ImageGrab

import config
import languages
from wsl_bridge import wsl
from security_manager import security
from tts_engine import speak


# ═══════════════════════════════════════════════════════════════
# 1. TELEMETRY & DIAGNOSTICS
# ═══════════════════════════════════════════════════════════════

def handle_diagnostics() -> str:
    active  = languages.get_active_language()
    lang_id = active.get("id", "english")
    cpu    = int(psutil.cpu_percent(interval=0.5))
    ram    = psutil.virtual_memory()
    disk   = psutil.disk_usage("C:\\")
    disk_f = round(disk.free / (1024 ** 3), 1)
    disk_t = round(disk.total / (1024 ** 3), 1)
    battery = psutil.sensors_battery()
    if battery:
        bat_pct = int(battery.percent)
        state   = "plugged in" if battery.power_plugged else "on battery"
        bat_str = f"Power cells at {bat_pct} percent, {state}."
    else:
        bat_str = "Running on direct AC mains power."
    boot_time = datetime.datetime.fromtimestamp(psutil.boot_time())
    uptime    = datetime.datetime.now() - boot_time
    hours, r  = divmod(int(uptime.total_seconds()), 3600)
    minutes   = r // 60
    report = (
        f"Diagnostics complete, {config.USER_TITLE}. "
        f"CPU load {cpu} percent. RAM utilisation {int(ram.percent)} percent. "
        f"Disk: {disk_f} of {disk_t} gigabytes free. "
        f"{bat_str} System uptime: {hours} hours, {minutes} minutes."
    )
    speak(report)
    return report


def handle_battery() -> str:
    bat = psutil.sensors_battery()
    if bat is None:
        msg = f"System is operating on dedicated AC mains power, {config.USER_TITLE}."
    else:
        pct    = int(bat.percent)
        state  = "plugged in and charging" if bat.power_plugged else "discharging"
        remain = ""
        if bat.secsleft > 0 and not bat.power_plugged:
            h, m   = divmod(bat.secsleft // 60, 60)
            remain = f" Estimated {h} hours and {m} minutes remaining."
        msg = f"Power cells at {pct} percent, {config.USER_TITLE}. Currently {state}.{remain}"
    speak(msg)
    return msg


def handle_cpu() -> str:
    per_core = psutil.cpu_percent(percpu=True, interval=0.5)
    overall  = int(sum(per_core) / len(per_core))
    cores    = len(per_core)
    freq     = psutil.cpu_freq()
    freq_str = f" running at {round(freq.current / 1000, 2)} gigahertz" if freq else ""
    msg = f"Processor telemetry, {config.USER_TITLE}: {cores}-core CPU{freq_str}. Overall load {overall} percent."
    speak(msg)
    return msg


def handle_ram() -> str:
    ram   = psutil.virtual_memory()
    total = round(ram.total / (1024 ** 3), 1)
    used  = round(ram.used  / (1024 ** 3), 1)
    msg   = f"Memory status: {used} of {total} gigabytes in use, {int(ram.percent)} percent utilisation, {config.USER_TITLE}."
    speak(msg)
    return msg


# ═══════════════════════════════════════════════════════════════
# 2. SECURITY & WORKSTATION PROTOCOLS
# ═══════════════════════════════════════════════════════════════

def handle_lock_workstation() -> str:
    speak(f"Locking your workstation, {config.USER_TITLE}.")
    try:
        ctypes.windll.user32.LockWorkStation()
        return "Workstation locked."
    except Exception as e:
        return f"Lock failed: {e}"


def handle_screenshot() -> str:
    try:
        ts       = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"aishu_snapshot_{ts}.png"
        filepath = config.SCREENSHOTS_DIR / filename
        try:
            image = ImageGrab.grab()
        except Exception:
            from PIL import Image
            image = Image.new("RGB", (1920, 1080), color=(10, 16, 30))
        image.save(str(filepath))
        msg = f"Visual capture archived, {config.USER_TITLE}. File saved to your screenshots directory."
        speak(msg)
        return msg
    except Exception as e:
        speak(f"Apologies, {config.USER_TITLE}. Visual capture encountered an error.")
        return f"Screenshot error: {e}"


def handle_minimize_windows() -> str:
    speak(f"Clearing your workspace, {config.USER_TITLE}.")
    try:
        subprocess.run(
            ["powershell", "-Command", "(New-Object -ComObject Shell.Application).MinimizeAll()"],
            capture_output=True,
        )
        return "Desktop cleared."
    except Exception as e:
        return f"Minimize error: {e}"


def handle_shutdown_system() -> str:
    speak(f"Initiating full workstation shutdown sequence, {config.USER_TITLE}. Goodbye.")
    os.system("shutdown /s /t 5")
    return "Shutdown initiated."


def handle_restart_system() -> str:
    speak(f"Restarting the workstation now, {config.USER_TITLE}.")
    os.system("shutdown /r /t 5")
    return "Restart initiated."


def handle_sleep_system() -> str:
    speak(f"Initiating sleep mode, {config.USER_TITLE}.")
    os.system("rundll32.exe powrprof.dll,SetSuspendState 0,1,0")
    return "Sleep initiated."


def handle_volume(action: str) -> str:
    user32 = ctypes.windll.user32
    if action in ("mute", "unmute"):
        user32.keybd_event(0xAD, 0, 0, 0)
        user32.keybd_event(0xAD, 0, 2, 0)
        msg = f"Audio mute state toggled, {config.USER_TITLE}."
    elif action == "up":
        for _ in range(5):
            user32.keybd_event(0xAF, 0, 0, 0)
            user32.keybd_event(0xAF, 0, 2, 0)
        msg = f"Volume increased, {config.USER_TITLE}."
    elif action == "down":
        for _ in range(5):
            user32.keybd_event(0xAE, 0, 0, 0)
            user32.keybd_event(0xAE, 0, 2, 0)
        msg = f"Volume decreased, {config.USER_TITLE}."
    else:
        msg = f"Volume parameter not recognised, {config.USER_TITLE}."
    speak(msg)
    return msg


# ═══════════════════════════════════════════════════════════════
# 3. TIME, DATE & CALENDAR
# ═══════════════════════════════════════════════════════════════

def handle_time() -> str:
    t_str = datetime.datetime.now().strftime("%I:%M %p")
    msg = f"The current time is {t_str}, {config.USER_TITLE}."
    speak(msg)
    return msg


def handle_date() -> str:
    d_str = datetime.datetime.now().strftime("%A, %B %d, %Y")
    msg = f"Today is {d_str}, {config.USER_TITLE}."
    speak(msg)
    return msg


def handle_day() -> str:
    day = datetime.datetime.now().strftime("%A")
    msg = f"Today is {day}, {config.USER_TITLE}."
    speak(msg)
    return msg


# ═══════════════════════════════════════════════════════════════
# 4. NOTES & REMINDERS
# ═══════════════════════════════════════════════════════════════

def handle_take_note(content: str) -> str:
    if not content:
        speak(f"What would you like me to note, {config.USER_TITLE}?")
        return "No content specified."
    ts        = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    note_file = config.NOTES_DIR / "aishu_notes.txt"
    entry     = f"[{ts}] {content}\n"
    with open(note_file, "a", encoding="utf-8") as f:
        f.write(entry)
    msg = f"Noted and logged, {config.USER_TITLE}."
    speak(msg)
    return msg


def handle_read_notes() -> str:
    note_file = config.NOTES_DIR / "aishu_notes.txt"
    if not note_file.exists():
        msg = f"Your notes archive is empty, {config.USER_TITLE}."
        speak(msg)
        return msg
    with open(note_file, "r", encoding="utf-8") as f:
        lines = [l.strip() for l in f.readlines() if l.strip()]
    if not lines:
        msg = f"No notes on record, {config.USER_TITLE}."
        speak(msg)
        return msg
    recent = lines[-5:]
    msg    = f"Your {len(recent)} most recent notes, {config.USER_TITLE}: " + " | ".join(recent)
    speak(msg)
    return msg


def handle_clear_notes() -> str:
    note_file = config.NOTES_DIR / "aishu_notes.txt"
    if note_file.exists():
        note_file.unlink()
    msg = f"Notes archive cleared, {config.USER_TITLE}."
    speak(msg)
    return msg


# ═══════════════════════════════════════════════════════════════
# 5. WEB & INTELLIGENCE
# ═══════════════════════════════════════════════════════════════

def handle_open_website(site_name: str, url: str) -> str:
    speak(f"Opening {site_name} for you, {config.USER_TITLE}.")
    webbrowser.open(url)
    return f"Opened {site_name}."


def handle_youtube_play(query: str) -> str:
    if not query:
        query = "AC DC Thunderstruck"
    encoded = urllib.parse.quote_plus(query)
    url     = f"https://www.youtube.com/results?search_query={encoded}"
    speak(f"Streaming {query} on YouTube, {config.USER_TITLE}.")
    webbrowser.open(url)
    return f"Playing {query} on YouTube."


def handle_search(query: str) -> str:
    if not query:
        speak(f"Please state your search query, {config.USER_TITLE}.")
        return "No query."
    encoded = urllib.parse.quote_plus(query)
    url     = f"https://www.google.com/search?q={encoded}"
    speak(f"Querying global archives for {query}, {config.USER_TITLE}.")
    webbrowser.open(url)
    return f"Searched: {query}."


def handle_wikipedia(query: str) -> str:
    if not query:
        speak(f"Please state the subject, {config.USER_TITLE}.")
        return "No query."
    speak(f"Retrieving intelligence on {query}, {config.USER_TITLE}.")
    try:
        import wikipedia
        summary = wikipedia.summary(query, sentences=2)
        speak(summary)
        return summary
    except Exception as e:
        speak(f"My apologies, {config.USER_TITLE}. Intelligence on {query} was inconclusive.")
        return f"Wikipedia error: {e}"


def handle_weather(city: str = "") -> str:
    city_clean = city.strip()
    c = urllib.parse.quote_plus(city_clean) if city_clean else ""
    url = f"https://wttr.in/{c}?format=%l:+%C+%t+(humidity:+%h,+wind:+%w)"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "curl/7.68.0"})
        with urllib.request.urlopen(req, timeout=3.5) as resp:
            data = resp.read().decode("utf-8").strip()
            if data:
                report = f"Current atmospheric conditions: {data}, {config.USER_TITLE}."
                speak(report)
                return report
    except Exception:
        pass
    target = city_clean or "my location"
    encoded = urllib.parse.quote_plus(f"weather in {target}")
    webbrowser.open(f"https://www.google.com/search?q={encoded}")
    msg = f"Opening weather telemetry for {target}, {config.USER_TITLE}."
    speak(msg)
    return msg


def handle_news() -> str:
    try:
        import xml.etree.ElementTree as ET
        url = "https://news.google.com/rss?hl=en-IN&gl=IN&ceid=IN:en"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=3.5) as resp:
            tree = ET.fromstring(resp.read())
            items = tree.findall(".//item")[:3]
            headlines = [item.find("title").text for item in items if item.find("title") is not None]
            if headlines:
                speak(f"Top intelligence briefings for today, {config.USER_TITLE}:")
                for h in headlines:
                    h_clean = h.rsplit(" - ", 1)[0]
                    speak(h_clean)
                return "Delivered latest news briefing."
    except Exception:
        pass
    speak(f"Accessing global news archives, {config.USER_TITLE}.")
    webbrowser.open("https://news.google.com")
    return "Opened Google News."


def handle_maps(query: str) -> str:
    if not query:
        speak(f"Please state the destination, {config.USER_TITLE}.")
        return "No destination."
    encoded = urllib.parse.quote_plus(query)
    url     = f"https://maps.google.com/maps?q={encoded}"
    speak(f"Plotting navigation to {query}, {config.USER_TITLE}.")
    webbrowser.open(url)
    return f"Maps: {query}."


def handle_translate(query: str) -> str:
    encoded = urllib.parse.quote_plus(query)
    url     = f"https://translate.google.com/?text={encoded}"
    speak(f"Opening translation matrix, {config.USER_TITLE}.")
    webbrowser.open(url)
    return f"Translate: {query}."


# ═══════════════════════════════════════════════════════════════
# 6. MATHEMATICS
# ═══════════════════════════════════════════════════════════════

def handle_calculate(expr: str) -> str:
    if not expr:
        speak(f"Please state the calculation, {config.USER_TITLE}.")
        return "No expression."
    safe_names = {
        "abs": abs, "round": round, "min": min, "max": max,
        "pow": pow, "sqrt": math.sqrt, "pi": math.pi, "e": math.e,
        "sin": math.sin, "cos": math.cos, "tan": math.tan,
        "log": math.log, "log10": math.log10,
        "ceil": math.ceil, "floor": math.floor,
    }
    expr_clean = (
        expr.replace("plus", "+").replace("minus", "-")
            .replace("times", "*").replace("multiplied by", "*")
            .replace("divided by", "/").replace("to the power of", "**")
            .replace("squared", "**2").replace("cubed", "**3")
            .replace("x", "*")
    )
    try:
        result = eval(expr_clean, {"__builtins__": {}}, safe_names)
        result_str = f"{result:,.6g}"
        msg = f"The result of {expr} is {result_str}, {config.USER_TITLE}."
        speak(msg)
        return msg
    except Exception:
        msg = f"I was unable to evaluate that expression, {config.USER_TITLE}."
        speak(msg)
        return msg


# ═══════════════════════════════════════════════════════════════
# 7. ENTERTAINMENT & PERSONALITY
# ═══════════════════════════════════════════════════════════════

JARVIS_JOKES = [
    "Why do programmers prefer dark mode? Because light attracts bugs, {title}.",
    "I told a joke about construction once. I'm still working on it, {title}.",
    "Why did the scarecrow win an award? Because he was outstanding in his field, {title}.",
    "Parallel lines have so much in common. It's a shame they'll never meet, {title}.",
    "What do you call a fish without eyes? A fsh. Though personally I prefer tuna, {title}.",
]

JARVIS_COMPLIMENTS = [
    "Your intellect continues to impress me, {title}.",
    "A most astute observation, {title}.",
    "As always, your instincts are impeccable, {title}.",
]

MOTIVATIONAL_QUOTES = [
    "The best way to predict the future is to create it, {title}.",
    "It always seems impossible until it is done, {title}.",
    "Success is not final, failure is not fatal — it is the courage to continue that counts, {title}.",
]


def handle_joke() -> str:
    joke = random.choice(JARVIS_JOKES).format(title=config.USER_TITLE)
    speak(joke)
    return joke


def handle_compliment() -> str:
    msg = random.choice(JARVIS_COMPLIMENTS).format(title=config.USER_TITLE)
    speak(msg)
    return msg


def handle_motivate() -> str:
    msg = random.choice(MOTIVATIONAL_QUOTES).format(title=config.USER_TITLE)
    speak(msg)
    return msg


def handle_flip_coin() -> str:
    result = random.choice(["Heads", "Tails"])
    msg = f"The coin lands on {result}, {config.USER_TITLE}."
    speak(msg)
    return msg


def handle_roll_dice(sides: int = 6) -> str:
    result = random.randint(1, sides)
    msg = f"Rolling a {sides}-sided die — you got {result}, {config.USER_TITLE}."
    speak(msg)
    return msg


# ═══════════════════════════════════════════════════════════════
# 8. APPLICATIONS LAUNCHER
# ═══════════════════════════════════════════════════════════════

def handle_open_app(app_name: str, command: str) -> str:
    speak(f"Initialising {app_name}, {config.USER_TITLE}.")
    try:
        subprocess.Popen(command, shell=True)
        return f"Opened {app_name}."
    except Exception as e:
        speak(f"Unable to initialise {app_name}, {config.USER_TITLE}.")
        return f"App launch error: {e}"


# ═══════════════════════════════════════════════════════════════
# 9. NEW — INTERNET SPEED TEST
# ═══════════════════════════════════════════════════════════════

def handle_speed_test() -> str:
    speak(f"Running internet speed test. This will take a moment, {config.USER_TITLE}.")
    try:
        import speedtest
        st = speedtest.Speedtest()
        st.get_best_server()
        dl = st.download() / 1_000_000
        ul = st.upload() / 1_000_000
        ping_val = st.results.ping
        msg = (
            f"Speed test complete, {config.USER_TITLE}. "
            f"Download: {dl:.1f} megabits per second. "
            f"Upload: {ul:.1f} megabits per second. "
            f"Ping: {ping_val:.0f} milliseconds."
        )
        speak(msg)
        _notify("Speed Test", msg)
        return msg
    except Exception as e:
        msg = f"Speed test failed, {config.USER_TITLE}. {e}"
        speak(msg)
        return msg


# ═══════════════════════════════════════════════════════════════
# 10. NEW — SCREEN BRIGHTNESS CONTROL
# ═══════════════════════════════════════════════════════════════

def handle_brightness(action: str) -> str:
    try:
        import screen_brightness_control as sbc
        current = sbc.get_brightness(display=0)
        if isinstance(current, list):
            current = current[0]

        if action == "up":
            new_val = min(current + 25, 100)
            sbc.set_brightness(new_val, display=0)
            msg = f"Brightness increased to {new_val} percent, {config.USER_TITLE}."
        elif action == "down":
            new_val = max(current - 25, 0)
            sbc.set_brightness(new_val, display=0)
            msg = f"Brightness decreased to {new_val} percent, {config.USER_TITLE}."
        elif action == "max":
            sbc.set_brightness(100, display=0)
            msg = f"Brightness set to maximum, {config.USER_TITLE}."
        elif action == "min":
            sbc.set_brightness(10, display=0)
            msg = f"Brightness set to minimum, {config.USER_TITLE}."
        else:
            msg = f"Current brightness is {current} percent, {config.USER_TITLE}."
        speak(msg)
        return msg
    except Exception as e:
        msg = f"Brightness control unavailable, {config.USER_TITLE}. {e}"
        speak(msg)
        return msg


# ═══════════════════════════════════════════════════════════════
# 11. NEW — CLIPBOARD MANAGER
# ═══════════════════════════════════════════════════════════════

_clipboard_history = []


def handle_clipboard(action: str) -> str:
    global _clipboard_history
    try:
        import pyperclip
    except ImportError:
        msg = f"Clipboard module not available, {config.USER_TITLE}."
        speak(msg)
        return msg

    if action == "read":
        content = pyperclip.paste()
        if content:
            _clipboard_history.append(content)
            preview = content[:100]
            msg = f"Clipboard contains: {preview}"
            speak(msg)
            return msg
        else:
            msg = f"Clipboard is empty, {config.USER_TITLE}."
            speak(msg)
            return msg
    elif action == "history":
        if _clipboard_history:
            msg = f"You have {len(_clipboard_history)} items in clipboard history, {config.USER_TITLE}."
            speak(msg)
            return msg
        else:
            msg = f"Clipboard history is empty, {config.USER_TITLE}."
            speak(msg)
            return msg
    elif action == "clear":
        _clipboard_history.clear()
        pyperclip.copy("")
        msg = f"Clipboard cleared, {config.USER_TITLE}."
        speak(msg)
        return msg
    return f"Unknown clipboard action: {action}"


# ═══════════════════════════════════════════════════════════════
# 12. NEW — DESKTOP NOTIFICATIONS
# ═══════════════════════════════════════════════════════════════

def _notify(title: str, message: str):
    """Sends a Windows toast notification."""
    try:
        from plyer import notification
        notification.notify(
            title=title,
            message=message[:200],
            app_name="RAM",
            timeout=5,
        )
    except Exception:
        pass


# ═══════════════════════════════════════════════════════════════
# 13. NEW — PROCESS MANAGEMENT
# ═══════════════════════════════════════════════════════════════

def handle_list_processes() -> str:
    procs = []
    for p in psutil.process_iter(["pid", "name", "memory_percent"]):
        try:
            procs.append((p.info["name"], p.info["memory_percent"] or 0))
        except Exception:
            pass
    top = sorted(procs, key=lambda x: x[1], reverse=True)[:5]
    summary = ", ".join(f"{name} at {mem:.1f}%" for name, mem in top)
    msg = f"Top processes by memory, {config.USER_TITLE}: {summary}."
    speak(msg)
    return msg


def handle_kill_process(name: str) -> str:
    killed = 0
    proc_clean = name.strip().lower().replace(".exe", "")
    for p in psutil.process_iter(["pid", "name"]):
        try:
            if proc_clean in p.info["name"].lower():
                p.terminate()
                killed += 1
        except Exception:
            pass
    if killed:
        msg = f"Terminated {killed} instance(s) of {name}, {config.USER_TITLE}."
    else:
        msg = f"No process matching {name} found, {config.USER_TITLE}."
    speak(msg)
    return msg


# ═══════════════════════════════════════════════════════════════
# 14. NEW — WINDOW MANAGEMENT
# ═══════════════════════════════════════════════════════════════

def handle_window_action(action: str) -> str:
    """Window snapping and management using keyboard shortcuts."""
    user32 = ctypes.windll.user32
    VK_LWIN = 0x5B

    def _send_win_key(vk_key):
        user32.keybd_event(VK_LWIN, 0, 0, 0)
        user32.keybd_event(vk_key, 0, 0, 0)
        user32.keybd_event(vk_key, 0, 2, 0)
        user32.keybd_event(VK_LWIN, 0, 2, 0)

    if action == "snap_left":
        _send_win_key(0x25)  # Win + Left
        msg = f"Window snapped to the left, {config.USER_TITLE}."
    elif action == "snap_right":
        _send_win_key(0x27)  # Win + Right
        msg = f"Window snapped to the right, {config.USER_TITLE}."
    elif action == "maximize":
        _send_win_key(0x26)  # Win + Up
        msg = f"Window maximized, {config.USER_TITLE}."
    elif action == "minimize":
        _send_win_key(0x28)  # Win + Down
        msg = f"Window minimized, {config.USER_TITLE}."
    elif action == "switch":
        # Alt + Tab
        user32.keybd_event(0x12, 0, 0, 0)  # Alt down
        user32.keybd_event(0x09, 0, 0, 0)  # Tab down
        user32.keybd_event(0x09, 0, 2, 0)  # Tab up
        user32.keybd_event(0x12, 0, 2, 0)  # Alt up
        msg = f"Switched to previous window, {config.USER_TITLE}."
    else:
        msg = f"Unknown window action: {action}"
    speak(msg)
    return msg


# ═══════════════════════════════════════════════════════════════
# 15. NEW — NETWORK CONNECTIVITY CHECK
# ═══════════════════════════════════════════════════════════════

def handle_network_check() -> str:
    try:
        urllib.request.urlopen("https://www.google.com", timeout=3)
        # Get IP info
        try:
            req = urllib.request.Request("https://api.ipify.org?format=text")
            with urllib.request.urlopen(req, timeout=3) as resp:
                ip = resp.read().decode().strip()
            msg = f"Network is online, {config.USER_TITLE}. Your public IP is {ip}."
        except Exception:
            msg = f"Network is online, {config.USER_TITLE}."
        speak(msg)
        return msg
    except Exception:
        msg = f"Network appears to be offline, {config.USER_TITLE}."
        speak(msg)
        return msg


# ═══════════════════════════════════════════════════════════════
# 16. LANGUAGE SWITCHING
# ═══════════════════════════════════════════════════════════════

def handle_language_switch(cmd: str) -> Tuple[bool, str]:
    cmd_lower = cmd.lower().strip()
    if any(q in cmd_lower for q in ["what languages", "list languages", "supported languages"]):
        lang_list = languages.list_available_languages()
        msg = f"I am fluent in the following languages, {config.USER_TITLE}: {lang_list}."
        speak(msg)
        return True, msg

    if any(q in cmd_lower for q in ["what accents", "list accents", "supported accents"]):
        accent_list = languages.list_available_accents()
        msg = f"My available accent profiles are: {accent_list}, {config.USER_TITLE}."
        speak(msg)
        return True, msg

    if "accent" in cmd_lower:
        accent_query = (
            cmd_lower.replace("switch accent to", "")
                     .replace("change accent to", "")
                     .replace("speak in", "")
                     .replace("talk in", "")
                     .replace("with", "")
                     .replace("use", "")
                     .replace("accent", "")
                     .strip()
        )
        accent = languages.set_active_accent(accent_query)
        if accent:
            msg = f"Accent switched to {accent['name']}, {config.USER_TITLE}."
            speak(msg)
            return True, msg

    switch_triggers = [
        "switch language to", "change language to", "switch to", "change to",
        "speak in", "talk in", "language to",
    ]
    target = None
    for trigger in switch_triggers:
        if trigger in cmd_lower:
            parts     = cmd_lower.split(trigger)
            candidate = parts[-1].strip() or parts[0].strip()
            target    = languages.find_language(candidate)
            if target:
                break

    if not target:
        for lang_id, info in languages.INDIAN_LANGUAGES.items():
            if info["native_name"].lower() in cmd_lower or lang_id in cmd_lower:
                if len(cmd_lower.split()) <= 3:
                    target = info
                    break

    if target:
        languages.set_active_language(target["id"])
        confirm = target["confirm_msg"]
        speak(confirm)
        return True, confirm

    return False, ""


# ═══════════════════════════════════════════════════════════════
# 17. STARK PROTOCOLS
# ═══════════════════════════════════════════════════════════════

def handle_stark_protocol(cmd_lower: str) -> Tuple[bool, str]:
    for keyword, response_tpl in config.STARK_PROTOCOLS.items():
        if keyword in cmd_lower:
            msg = response_tpl.format(title=config.USER_TITLE)
            speak(msg)
            return True, msg
    return False, ""


# ═══════════════════════════════════════════════════════════════
# 18. NATURAL-LANGUAGE HELPERS
# ═══════════════════════════════════════════════════════════════

_active_timers = {}


def _normalize_command(text: str) -> str:
    """Normalise common speech-recognition variants before intent matching."""
    text = text.strip().lower()
    replacements = {
        "what's": "what is",
        "whatre": "what are",
        "please ": "",
        "would you ": "",
        "could you ": "",
        "can you ": "",
        "kindly ": "",
        "show me ": "show ",
        "tell me ": "",
        "ram ": "",
    }
    for old, new in replacements.items():
        text = text.replace(old, new)
    text = re.sub(r"[,.!?]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _remove_prefix(text: str, prefixes: Tuple[str, ...]) -> str:
    for prefix in prefixes:
        if text.startswith(prefix):
            return text[len(prefix):].strip()
    return text.strip()


def _parse_duration(text: str) -> int:
    """Parse a duration in seconds from phrases such as '1 hour 20 minutes'."""
    total = 0
    for amount, unit in re.findall(
        r"(\d+(?:\.\d+)?)\s*(hours?|hrs?|hr|minutes?|mins?|min|seconds?|secs?|sec)",
        text,
    ):
        value = float(amount)
        unit = unit.rstrip("s")
        if unit in ("hour", "hr"):
            total += int(value * 3600)
        elif unit in ("minute", "min"):
            total += int(value * 60)
        else:
            total += int(value)
    return total


def _format_duration(seconds: int) -> str:
    hours, remainder = divmod(seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    parts = []
    if hours:
        parts.append(f"{hours} hour{'s' if hours != 1 else ''}")
    if minutes:
        parts.append(f"{minutes} minute{'s' if minutes != 1 else ''}")
    if seconds or not parts:
        parts.append(f"{seconds} second{'s' if seconds != 1 else ''}")
    return " ".join(parts)


def _timer_finished(timer_id: str, label: str) -> None:
    _active_timers.pop(timer_id, None)
    message = f"{label or 'Timer'} complete, {config.USER_TITLE}."
    speak(message)
    _notify("RAM Timer", message)


def handle_timer(text: str) -> Tuple[bool, str]:
    cmd = text.lower()
    if any(q in cmd for q in ["cancel timers", "cancel timer", "stop timer", "stop timers"]):
        for timer in list(_active_timers.values()):
            timer.cancel()
        _active_timers.clear()
        msg = f"All timers cancelled, {config.USER_TITLE}."
        speak(msg)
        return True, msg

    duration = _parse_duration(cmd)
    if duration <= 0:
        msg = f"Please specify a timer duration, {config.USER_TITLE}."
        speak(msg)
        return True, msg

    label_match = re.search(r"(?:called|named|for)\s+(.+?)(?:\s+in\s+|\s+after\s+|$)", cmd)
    label = label_match.group(1).strip() if label_match else "Timer"
    timer_id = f"timer_{len(_active_timers) + 1}_{int(time.time())}"
    timer = threading.Timer(duration, _timer_finished, args=(timer_id, label))
    timer.daemon = True
    timer.start()
    _active_timers[timer_id] = timer
    msg = f"Timer set for {_format_duration(duration)}, {config.USER_TITLE}."
    speak(msg)
    return True, msg


def handle_reminder(text: str) -> str:
    duration = _parse_duration(text)
    content = re.sub(
        r"\b(?:remind me (?:to )?|in \d+(?:\.\d+)?\s*(?:hours?|hrs?|hr|minutes?|mins?|min|seconds?|secs?|sec)|after \d+(?:\.\d+)?\s*(?:hours?|hrs?|hr|minutes?|mins?|min|seconds?|secs?|sec)|at \d+(?::\d+)?.*)",
        "",
        text,
        flags=re.IGNORECASE,
    ).strip(" .")
    if duration <= 0:
        msg = f"I need a time for that reminder, {config.USER_TITLE}. For example, remind me in 10 minutes to call home."
        speak(msg)
        return msg
    if not content:
        content = "Reminder"

    timer_id = f"reminder_{len(_active_timers) + 1}_{int(time.time())}"
    timer = threading.Timer(duration, _timer_finished, args=(timer_id, content))
    timer.daemon = True
    timer.start()
    _active_timers[timer_id] = timer
    msg = f"Reminder set for {_format_duration(duration)}: {content}, {config.USER_TITLE}."
    speak(msg)
    return msg


def _send_shortcut(*keys: int) -> None:
    user32 = ctypes.windll.user32
    for key in keys:
        user32.keybd_event(key, 0, 0, 0)
    for key in reversed(keys):
        user32.keybd_event(key, 0, 2, 0)


# ═══════════════════════════════════════════════════════════════
# SITE_MAP and APP_MAP — used by dispatcher
# ═══════════════════════════════════════════════════════════════

SITE_MAP = {
    "youtube":        ("YouTube",        "https://youtube.com"),
    "google":         ("Google",         "https://google.com"),
    "github":         ("GitHub",         "https://github.com"),
    "reddit":         ("Reddit",         "https://reddit.com"),
    "stackoverflow":  ("Stack Overflow", "https://stackoverflow.com"),
    "stack overflow":  ("Stack Overflow", "https://stackoverflow.com"),
    "netflix":        ("Netflix",        "https://netflix.com"),
    "spotify":        ("Spotify",        "https://open.spotify.com"),
    "twitter":        ("Twitter / X",    "https://twitter.com"),
    "linkedin":       ("LinkedIn",       "https://linkedin.com"),
    "amazon":         ("Amazon",         "https://amazon.in"),
    "gmail":          ("Gmail",          "https://mail.google.com"),
    "whatsapp":       ("WhatsApp Web",   "https://web.whatsapp.com"),
    "instagram":      ("Instagram",      "https://instagram.com"),
    "wikipedia":      ("Wikipedia",      "https://wikipedia.org"),
    "chatgpt":        ("ChatGPT",        "https://chatgpt.com"),
}

APP_MAP = {
    ("vs code", "visual studio code", "vscode", "code"): ("Visual Studio Code", "code"),
    ("chrome", "google chrome"):                          ("Google Chrome",      "start chrome"),
    ("firefox",):                                         ("Firefox",            "start firefox"),
    ("edge", "microsoft edge"):                           ("Microsoft Edge",     "start msedge"),
    ("notepad",):                                         ("Notepad",            "notepad.exe"),
    ("calculator", "calc"):                               ("Calculator",         "calc.exe"),
    ("terminal", "command prompt", "cmd", "powershell"):  ("Terminal",           "wt.exe"),
    ("file explorer", "explorer", "windows explorer"):    ("File Explorer",      "explorer.exe"),
    ("task manager",):                                    ("Task Manager",       "taskmgr.exe"),
    ("paint",):                                           ("Paint",              "mspaint.exe"),
    ("word",):                                            ("Microsoft Word",     "start winword"),
    ("excel",):                                           ("Microsoft Excel",    "start excel"),
    ("powerpoint",):                                      ("PowerPoint",         "start powerpnt"),
    ("spotify",):                                         ("Spotify",            "start spotify"),
    ("discord",):                                         ("Discord",            "start discord"),
    ("steam",):                                           ("Steam",              "start steam"),
    ("vlc",):                                             ("VLC Media Player",   "start vlc"),
    ("settings", "windows settings"):                     ("Settings",           "start ms-settings:"),
    ("snipping tool", "snip"):                            ("Snipping Tool",      "snippingtool"),
    ("control panel",):                                   ("Control Panel",      "control"),
    ("device manager",):                                  ("Device Manager",     "devmgmt.msc"),
    ("disk management",):                                 ("Disk Management",    "diskmgmt.msc"),
    ("event viewer",):                                    ("Event Viewer",       "eventvwr.msc"),
}


# ═══════════════════════════════════════════════════════════════
# MAIN COMMAND DISPATCHER
# Every single path returns a consistent 3-tuple:
#   (handled: bool, should_continue: bool, message: str)
# ═══════════════════════════════════════════════════════════════

def execute_command(cmd: str) -> Tuple[bool, bool, str]:
    """
    Executes a recognised RAM command.
    Returns: (handled, should_continue, message)
    """
    cmd_clean = cmd.strip()
    cmd_lower = _normalize_command(cmd_clean)

    # ── Shutdown / Exit ────────────────────────────────────────
    exit_words = ["exit", "quit", "goodbye", "bye", "shut down ram", "power down", "go offline"]
    if any(k in cmd_lower for k in exit_words):
        msg = f"Shutting down core systems. Have a pleasant evening, {config.USER_TITLE}."
        speak(msg)
        return True, False, msg

    if any(k in cmd_lower for k in ["shutdown computer", "shutdown system", "turn off pc", "shut down the computer"]):
        msg = handle_shutdown_system()
        return True, False, msg

    if any(k in cmd_lower for k in ["restart computer", "restart system", "reboot"]):
        msg = handle_restart_system()
        return True, False, msg

    if "sleep" in cmd_lower and any(k in cmd_lower for k in ["computer", "system", "pc"]):
        msg = handle_sleep_system()
        return True, True, msg

    # ── Language Switching ──────────────────────────────────────
    handled_lang, lang_msg = handle_language_switch(cmd_clean)
    if handled_lang:
        return True, True, lang_msg

    # ── Stark Protocols / Easter Eggs ──────────────────────────
    prot_handled, prot_msg = handle_stark_protocol(cmd_lower)
    if prot_handled:
        return True, True, prot_msg

    # ── Identity & Persona ─────────────────────────────────────
    if any(q in cmd_lower for q in ["are you there", "you there", "online", "are you listening"]):
        msg = f"Yes {config.USER_TITLE}, I'm online and listening."
        speak(msg)
        return True, True, msg

    if any(q in cmd_lower for q in ["who are you", "what is your name", "introduce yourself", "what are you"]):
        msg = (
            f"I am RAM, {config.ASSISTANT_FULL_NAME}. "
            f"Your personal autonomous AI desktop assistant on Windows 11 with full Ubuntu WSL integration, "
            f"dedicated to assisting {config.USER_TITLE} {config.USER_NAME}."
        )
        speak(msg)
        return True, True, msg

    if any(q in cmd_lower for q in ["how are you", "how do you do", "you doing"]):
        responses = [
            f"All systems nominal, {config.USER_TITLE}.",
            f"Fully operational, {config.USER_TITLE}. All cores at peak capacity.",
            f"Running diagnostics — everything is green, {config.USER_TITLE}.",
        ]
        msg = random.choice(responses)
        speak(msg)
        return True, True, msg

    if any(q in cmd_lower for q in ["what can you do", "help", "capabilities", "commands"]):
        msg = (
            f"My capabilities include: system diagnostics, app launching, media control, "
            f"speed tests, brightness control, clipboard management, weather, news, "
            f"notes, math, web search, process management, window snapping, "
            f"and full AI conversation via Gemini, {config.USER_TITLE}."
        )
        speak(msg)
        return True, True, msg

    if "reset conversation" in cmd_lower or "clear memory" in cmd_lower or "new session" in cmd_lower:
        from ai_brain import brain
        brain.reset_conversation()
        msg = f"Conversational memory cleared, {config.USER_TITLE}."
        return True, True, msg

    # ── Listening Control ──────────────────────────────────────
    if any(q in cmd_lower for q in ["pause listening", "stop listening", "be quiet", "go silent"]):
        from speech_listener import listener
        listener.pause_listening()
        msg = f"Listening paused, {config.USER_TITLE}."
        speak(msg)
        return True, True, msg

    if any(q in cmd_lower for q in ["resume listening", "start listening", "keep listening"]):
        from speech_listener import listener
        listener.resume_listening()
        msg = f"Listening resumed, {config.USER_TITLE}."
        speak(msg)
        return True, True, msg

    # ── Timers & Reminders ─────────────────────────────────────
    if any(q in cmd_lower for q in ["set timer", "start timer", "timer for", "countdown"]):
        if "cancel" in cmd_lower or "stop" in cmd_lower:
            handled, msg = handle_timer("cancel timer")
        else:
            handled, msg = handle_timer(cmd_lower)
        return True, True, msg

    if "remind me" in cmd_lower or cmd_lower.startswith("reminder"):
        msg = handle_reminder(cmd_lower)
        return True, True, msg

    # ── Calendar, Alarm & Clock ────────────────────────────────
    if any(q in cmd_lower for q in ["open calendar", "calendar", "my schedule", "open agenda"]):
        webbrowser.open("ms-settings:calendar")
        msg = f"Opening your calendar, {config.USER_TITLE}."
        speak(msg)
        return True, True, msg

    if any(q in cmd_lower for q in ["set alarm", "open alarm", "alarms"]):
        webbrowser.open("ms-settings:alarm")
        msg = f"Opening the Windows alarm clock, {config.USER_TITLE}."
        speak(msg)
        return True, True, msg

    # ── WSL ────────────────────────────────────────────────────
    if any(q in cmd_lower for q in ["wsl status", "ubuntu status", "check wsl", "is wsl running"]):
        stat = wsl.get_status()
        if stat.get("running"):
            msg = f"Ubuntu WSL active — {stat.get('default_distro', 'Ubuntu')}, kernel {stat.get('kernel', 'Linux')}."
        elif stat.get("available"):
            msg = f"WSL installed with {stat.get('default_distro', 'Ubuntu')} on standby."
        else:
            msg = "WSL not detected."
        speak(msg)
        return True, True, msg

    # ── NEW: Internet Speed Test ───────────────────────────────
    if any(q in cmd_lower for q in ["speed test", "internet speed", "wifi speed", "network speed", "bandwidth"]):
        msg = handle_speed_test()
        return True, True, msg

    # ── NEW: Network Check ─────────────────────────────────────
    if any(q in cmd_lower for q in ["check network", "am i online", "internet status", "network status", "check internet", "connectivity"]):
        msg = handle_network_check()
        return True, True, msg

    # ── NEW: Brightness Control ────────────────────────────────
    if "brightness" in cmd_lower:
        if any(w in cmd_lower for w in ["increase", "up", "raise", "higher"]):
            msg = handle_brightness("up")
        elif any(w in cmd_lower for w in ["decrease", "down", "lower", "dim"]):
            msg = handle_brightness("down")
        elif "max" in cmd_lower or "full" in cmd_lower:
            msg = handle_brightness("max")
        elif "min" in cmd_lower or "low" in cmd_lower:
            msg = handle_brightness("min")
        else:
            msg = handle_brightness("status")
        return True, True, msg

    # ── NEW: Clipboard ─────────────────────────────────────────
    if any(q in cmd_lower for q in ["clipboard", "what did i copy", "paste", "read clipboard"]):
        if "clear" in cmd_lower:
            msg = handle_clipboard("clear")
        elif "history" in cmd_lower:
            msg = handle_clipboard("history")
        else:
            msg = handle_clipboard("read")
        return True, True, msg

    # ── NEW: Process Management ────────────────────────────────
    if any(q in cmd_lower for q in ["list processes", "running processes", "top processes", "active processes"]):
        msg = handle_list_processes()
        return True, True, msg

    if cmd_lower.startswith("close app ") or cmd_lower.startswith("close application "):
        proc = _remove_prefix(cmd_lower, ("close app ", "close application "))
        from aishu_tools import close_application
        msg = close_application(proc)
        speak(msg)
        return True, True, msg

    if cmd_lower.startswith("kill ") or cmd_lower.startswith("close "):
        proc = cmd_lower.replace("kill ", "", 1).replace("close ", "", 1).strip()
        if proc:
            msg = handle_kill_process(proc)
            return True, True, msg

    # ── NEW: Window Management ─────────────────────────────────
    if any(q in cmd_lower for q in ["snap left", "move left", "window left"]):
        msg = handle_window_action("snap_left")
        return True, True, msg
    if any(q in cmd_lower for q in ["snap right", "move right", "window right"]):
        msg = handle_window_action("snap_right")
        return True, True, msg
    if any(q in cmd_lower for q in ["maximize window", "maximise window", "full screen"]):
        msg = handle_window_action("maximize")
        return True, True, msg
    if any(q in cmd_lower for q in ["switch window", "alt tab", "next window", "switch app"]):
        msg = handle_window_action("switch")
        return True, True, msg
    if any(q in cmd_lower for q in ["minimize window", "hide window"]):
        msg = handle_window_action("minimize")
        return True, True, msg

    # ── Hardware Telemetry ─────────────────────────────────────
    if any(q in cmd_lower for q in ["full diagnostics", "run diagnostics", "status report", "system status", "telemetry", "full report"]):
        msg = handle_diagnostics()
        return True, True, msg

    if any(q in cmd_lower for q in ["battery", "power level", "power cells", "battery status"]):
        msg = handle_battery()
        return True, True, msg

    if any(q in cmd_lower for q in ["cpu usage", "processor usage", "cpu load", "processor load", "check cpu", "cpu", "processor"]):
        msg = handle_cpu()
        return True, True, msg

    if any(q in cmd_lower for q in ["ram usage", "memory usage", "memory status", "check ram", "ram", "memory"]):
        msg = handle_ram()
        return True, True, msg

    # ── Security & Workstation ─────────────────────────────────
    if any(q in cmd_lower for q in ["lock workstation", "lock computer", "lock screen", "lock system"]):
        msg = handle_lock_workstation()
        return True, True, msg

    if any(q in cmd_lower for q in ["screenshot", "capture screen", "snapshot", "take screenshot"]):
        msg = handle_screenshot()
        return True, True, msg

    if any(q in cmd_lower for q in ["minimize windows", "show desktop", "minimize all", "clear desktop"]):
        msg = handle_minimize_windows()
        return True, True, msg

    # ── Keyboard & Text Shortcuts ─────────────────────────────
    shortcut_map = {
        "copy": (0x11, 0x43),
        "paste": (0x11, 0x56),
        "undo": (0x11, 0x5A),
        "redo": (0x11, 0x59),
        "select all": (0x11, 0x41),
        "save this": (0x11, 0x53),
        "save file": (0x11, 0x53),
        "close tab": (0x11, 0x57),
        "new tab": (0x11, 0x54),
        "refresh": (0x7A,),
        "lock keyboard": (0x5B, 0x4C),
    }
    for phrase, keys in shortcut_map.items():
        if phrase in cmd_lower:
            _send_shortcut(*keys)
            msg = f"Executed {phrase}, {config.USER_TITLE}."
            speak(msg)
            return True, True, msg

    if cmd_lower.startswith("type ") or cmd_lower.startswith("enter "):
        text = _remove_prefix(cmd_lower, ("type ", "enter "))
        try:
            import pyperclip
            pyperclip.copy(text)
            _send_shortcut(0x11, 0x56)
            msg = f"Typed: {text}"
            speak(msg)
            return True, True, msg
        except Exception as e:
            msg = f"Typing unavailable, {config.USER_TITLE}. {e}"
            speak(msg)
            return True, True, msg

    if "volume up" in cmd_lower or "increase volume" in cmd_lower:
        msg = handle_volume("up")
        return True, True, msg

    if "volume down" in cmd_lower or "decrease volume" in cmd_lower or "lower volume" in cmd_lower:
        msg = handle_volume("down")
        return True, True, msg

    if "mute" in cmd_lower and "unmute" not in cmd_lower:
        msg = handle_volume("mute")
        return True, True, msg

    if "unmute" in cmd_lower:
        msg = handle_volume("unmute")
        return True, True, msg

    # ── Time & Date ────────────────────────────────────────────
    if any(t in cmd_lower for t in [
        "what time", "current time", "time now", "time please",
        "what is the time", "give me the time",
    ]):
        msg = handle_time()
        return True, True, msg

    if any(d in cmd_lower for d in [
        "what date", "today's date", "what is the date",
        "date today", "which date",
    ]):
        msg = handle_date()
        return True, True, msg

    if "what day" in cmd_lower or "which day" in cmd_lower:
        msg = handle_day()
        return True, True, msg

    # ── Notes ──────────────────────────────────────────────────
    if cmd_lower.startswith("note ") or cmd_lower.startswith("take note ") or cmd_lower.startswith("write down ") or cmd_lower.startswith("remember "):
        content = (
            cmd_lower.replace("take note ", "", 1)
                     .replace("write down ", "", 1)
                     .replace("remember ", "", 1)
                     .replace("note ", "", 1)
        ).strip()
        msg = handle_take_note(content)
        return True, True, msg

    if any(q in cmd_lower for q in ["read notes", "read my notes", "show notes", "what are my notes"]):
        msg = handle_read_notes()
        return True, True, msg

    if any(q in cmd_lower for q in ["clear notes", "delete notes", "erase notes"]):
        msg = handle_clear_notes()
        return True, True, msg

    # ── Mathematics ────────────────────────────────────────────
    if any(q in cmd_lower for q in ["calculate", "compute", "solve"]):
        for prefix in ["calculate", "compute", "solve"]:
            if cmd_lower.startswith(prefix):
                expr = cmd_lower[len(prefix):].strip()
                if any(c in expr for c in "0123456789+-*/^()"):
                    msg = handle_calculate(expr)
                    return True, True, msg
                break

    # ── Flip / Roll ────────────────────────────────────────────
    if "flip a coin" in cmd_lower or "flip coin" in cmd_lower or "heads or tails" in cmd_lower:
        msg = handle_flip_coin()
        return True, True, msg

    if "roll" in cmd_lower and "dice" in cmd_lower:
        m = re.search(r"(\d+)\s*(?:sided|side|d)", cmd_lower)
        sides = int(m.group(1)) if m else 6
        msg = handle_roll_dice(sides)
        return True, True, msg

    if "random number" in cmd_lower or "pick a number" in cmd_lower:
        bounds = [int(v) for v in re.findall(r"\d+", cmd_lower)]
        low, high = (bounds[0], bounds[1]) if len(bounds) >= 2 else (1, 100)
        msg = f"The random number is {random.randint(min(low, high), max(low, high))}, {config.USER_TITLE}."
        speak(msg)
        return True, True, msg

    # ── Entertainment ──────────────────────────────────────────
    if any(q in cmd_lower for q in ["tell me a joke", "joke", "make me laugh", "be funny"]):
        msg = handle_joke()
        return True, True, msg

    if any(q in cmd_lower for q in ["compliment me", "say something nice"]):
        msg = handle_compliment()
        return True, True, msg

    if any(q in cmd_lower for q in ["motivate me", "motivational quote", "inspire me"]):
        msg = handle_motivate()
        return True, True, msg

    # ── Media ──────────────────────────────────────────────────
    if cmd_lower.startswith("play ") or ("play" in cmd_lower and "youtube" in cmd_lower):
        song = cmd_lower.replace("play", "").replace("on youtube", "").replace("youtube", "").strip()
        msg = handle_youtube_play(song)
        return True, True, msg

    # ── Weather ────────────────────────────────────────────────
    if "weather" in cmd_lower or "temperature" in cmd_lower or "forecast" in cmd_lower:
        city = (
            cmd_lower.replace("weather in", "").replace("weather", "")
                     .replace("temperature in", "").replace("temperature", "")
                     .replace("forecast for", "").replace("forecast", "")
                     .strip()
        )
        msg = handle_weather(city)
        return True, True, msg

    # ── News ───────────────────────────────────────────────────
    if any(q in cmd_lower for q in ["latest news", "open news", "news briefing", "headlines", "news"]):
        msg = handle_news()
        return True, True, msg

    # ── Maps ───────────────────────────────────────────────────
    if any(q in cmd_lower for q in ["navigate to", "directions to", "map of", "show map"]):
        location = (
            cmd_lower.replace("navigate to", "").replace("directions to", "")
                     .replace("map of", "").replace("show map", "").strip()
        )
        msg = handle_maps(location)
        return True, True, msg

    # ── Translation ────────────────────────────────────────────
    if "translate" in cmd_lower:
        text = cmd_lower.replace("translate", "").strip()
        msg = handle_translate(text)
        return True, True, msg

    # ── Web Search ─────────────────────────────────────────────
    if any(cmd_lower.startswith(p) for p in ["search for ", "search ", "google ", "look for ", "look up ", "find "]):
        q = cmd_lower
        for prefix in ("search for ", "search ", "google ", "look for ", "look up ", "find "):
            if q.startswith(prefix):
                q = q[len(prefix):].strip()
                break
        msg = handle_search(q)
        return True, True, msg

    # ── Screen Vision ──────────────────────────────────────────
    if any(q in cmd_lower for q in ["what's on my screen", "what is on my screen", "analyze my screen", "look at my screen"]):
        from aishu_tools import analyze_screen
        speak(f"Analyzing display, {config.USER_TITLE}.")
        msg = analyze_screen(cmd_clean)
        speak(msg)
        return True, True, msg

    # ── Daily Briefing ─────────────────────────────────────────
    if any(q in cmd_lower for q in ["daily briefing", "morning briefing", "briefing"]):
        from aishu_tools import execute_stark_protocol
        speak(f"Preparing daily briefing, {config.USER_TITLE}.")
        msg = execute_stark_protocol("daily_briefing")
        speak(msg)
        return True, True, msg

    # ── Media Keys ─────────────────────────────────────────────
    if any(q in cmd_lower for q in ["pause music", "resume music", "play pause", "pause song"]):
        from aishu_tools import control_media
        control_media("play_pause")
        msg = f"Toggled media playback, {config.USER_TITLE}."
        speak(msg)
        return True, True, msg

    if any(q in cmd_lower for q in ["next song", "next track", "skip song"]):
        from aishu_tools import control_media
        control_media("next_track")
        msg = f"Next track, {config.USER_TITLE}."
        speak(msg)
        return True, True, msg

    if any(q in cmd_lower for q in ["previous song", "prev track", "previous track"]):
        from aishu_tools import control_media
        control_media("prev_track")
        msg = f"Previous track, {config.USER_TITLE}."
        speak(msg)
        return True, True, msg

    # ── Popular Sites ──────────────────────────────────────────
    for keyword, (name, url) in SITE_MAP.items():
        if cmd_lower in (f"open {keyword}", f"launch {keyword}", keyword):
            msg = handle_open_website(name, url)
            return True, True, msg

    # ── Desktop Applications ───────────────────────────────────
    for keywords, (app_name, app_cmd) in APP_MAP.items():
        for kw in keywords:
            if cmd_lower in (f"open {kw}", f"launch {kw}", f"start {kw}", f"run {kw}", kw):
                msg = handle_open_app(app_name, app_cmd)
                return True, True, msg

    # ── Folders & Arbitrary Applications ───────────────────────
    folder_aliases = {
        "downloads": str(Path.home() / "Downloads"),
        "documents": str(Path.home() / "Documents"),
        "pictures": str(Path.home() / "Pictures"),
        "videos": str(Path.home() / "Videos"),
        "music": str(Path.home() / "Music"),
        "desktop": str(Path.home() / "Desktop"),
        "home": str(Path.home()),
    }
    for folder_name, folder_path in folder_aliases.items():
        if any(q in cmd_lower for q in [
            f"open {folder_name}",
            f"show {folder_name}",
            f"open my {folder_name}",
            f"go to {folder_name}",
        ]):
            Path(folder_path).mkdir(parents=True, exist_ok=True)
            os.startfile(folder_path)
            msg = f"Opening {folder_name}, {config.USER_TITLE}."
            speak(msg)
            return True, True, msg

    if cmd_lower.startswith(("open ", "launch ", "start ", "run ")):
        target = _remove_prefix(cmd_lower, ("open ", "launch ", "start ", "run "))
        if target:
            from aishu_tools import open_application_or_site
            msg = open_application_or_site(target)
            speak(msg)
            return True, True, msg

    # ── Compound Command Splitter ("and" / "then") ─────────────
    # Executes multi-step commands sequentially (e.g. "open notepad and open calculator")
    if " and " in cmd_lower or " then " in cmd_lower:
        splitter = " and " if " and " in cmd_lower else " then "
        sub_cmds = [s.strip() for s in cmd_lower.split(splitter) if s.strip()]
        if len(sub_cmds) >= 2:
            results = []
            all_handled = True
            for sub in sub_cmds:
                sub_handled, sub_cont, sub_msg = execute_command(sub)
                if sub_handled:
                    results.append(sub_msg)
                else:
                    all_handled = False
                    break
            if all_handled:
                combined = " & ".join(results)
                return True, True, combined

    # ── Unhandled — route to Gemini AI Brain ──────────────────
    return False, True, ""
