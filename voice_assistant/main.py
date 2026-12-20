"""
RAM — Autonomous Personal AI Desktop Assistant (J.A.R.V.I.S. Mark X)
Main Entry Point & Background Runtime Coordinator.

Windows 11 + Ubuntu WSL Integration Edition.
"""

import sys
import argparse
import os

# Ensure UTF-8 output on Windows consoles
if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

import config
from core_engine import core
from startup_manager import configure_windows_startup, is_startup_enabled
from security_manager import security


RAM_BANNER = r"""
╔═══════════════════════════════════════════════════════════════════════╗
║                                                                      ║
║         ██████╗  █████╗ ███╗   ███╗                                  ║
║         ██╔══██╗██╔══██╗████╗ ████║                                  ║
║         ██████╔╝███████║██╔████╔██║                                  ║
║         ██╔══██╗██╔══██║██║╚██╔╝██║                                  ║
║         ██║  ██║██║  ██║██║ ╚═╝ ██║                                  ║
║         ╚═╝  ╚═╝╚═╝  ╚═╝╚═╝     ╚═╝                                  ║
║                                                                      ║
║    A U T O N O M O U S   P E R S O N A L   A I   A S S I S T A N T   ║
║    W I N D O W S   1 1   +   U B U N T U   W S L   E D I T I O N     ║
║                                                                      ║
╠═══════════════════════════════════════════════════════════════════════╣
║  IDENTITY: RAM   ·   MODE: ALWAYS-LISTENING   ·   AUTONOMOUS AGENT ║
╚═══════════════════════════════════════════════════════════════════════╝
"""


def check_dependencies() -> bool:
    """Verify critical dependencies are available."""
    missing = []

    # Check for Ollama
    try:
        import requests
        resp = requests.get(f"{config.OLLAMA_HOST.rstrip('/')}/api/tags", timeout=3)
        if resp.status_code != 200:
            missing.append("Ollama server (run 'ollama serve')")
        else:
            models = resp.json().get("models", [])
            model_names = [m["name"] for m in models]
            if config.OLLAMA_MODEL not in model_names:
                print(f"⚠️  Ollama model '{config.OLLAMA_MODEL}' not found. Available: {model_names}")
                print(f"   Run: ollama pull {config.OLLAMA_MODEL}")
    except Exception:
        missing.append("Ollama server (run 'ollama serve')")

    # Check microphone
    try:
        import speech_recognition as sr
        if not sr.Microphone.list_microphone_names():
            missing.append("Microphone (no input devices found)")
    except Exception:
        missing.append("Microphone/speech_recognition")

    # Check TTS
    try:
        import win32com.client
        win32com.client.Dispatch("SAPI.SpVoice")
    except Exception:
        missing.append("Windows SAPI TTS (pywin32)")

    if missing:
        print("⚠️  Missing dependencies:")
        for m in missing:
            print(f"   - {m}")
        print("\nRun: pip install -r requirements.txt")
        print("And ensure Ollama is running: ollama serve")
        return False

    return True


def stop_running_instance():
    """Finds and terminates any running RAM instance."""
    import psutil
    current_pid = os.getpid()
    stopped = 0
    for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
        try:
            if proc.info['pid'] == current_pid:
                continue
            cmdline = proc.info.get('cmdline') or []
            cmd_str = " ".join(cmdline).lower()
            if "python" in proc.info.get('name', '').lower() and "main.py" in cmd_str:
                proc.terminate()
                stopped += 1
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass

    if stopped > 0:
        print(f"✅ Successfully stopped {stopped} running RAM instance(s).")
    else:
        print("ℹ️ No active RAM instance is currently running.")


def main():
    parser = argparse.ArgumentParser(description="RAM Autonomous Personal Desktop Assistant (J.A.R.V.I.S. Mark X)")
    parser.add_argument("--gui", action="store_true", help="Launch RAM Desktop Dashboard immediately")
    parser.add_argument("--stop", action="store_true", help="Stop any running RAM background instance")
    parser.add_argument("--setup-startup", action="store_true", help="Register RAM in Windows Startup")
    parser.add_argument("--remove-startup", action="store_true", help="Remove RAM from Windows Startup")
    parser.add_argument("--check", action="store_true", help="Check dependencies and exit")
    parser.add_argument("--status", action="store_true", help="Show system status and exit")
    args = parser.parse_args()

    if args.stop:
        stop_running_instance()
        return

    if args.setup_startup:
        ok = configure_windows_startup(enable=True)
        print(f"Windows startup registration: {'SUCCESS' if ok else 'FAILED'}")
        return

    if args.remove_startup:
        ok = configure_windows_startup(enable=False)
        print(f"Windows startup removal: {'SUCCESS' if ok else 'FAILED'}")
        return

    if args.check:
        print("🔍 Checking RAM dependencies...")
        if check_dependencies():
            print("✅ All dependencies satisfied!")
        return

    if args.status:
        from ai_brain import brain
        from wsl_bridge import wsl
        import psutil

        print(RAM_BANNER)
        status = brain.get_status()
        print(f"🧠 Brain Status: {status['active_engine'].upper()} ({status['active_model']})")
        print(f"   Ollama: {status['ollama_status']['current_model']} @ {status['ollama_status']['host']}")
        print(f"   Models available: {len(status['ollama_status']['available_models'])}")
        print(f"   Gemini fallback: {'Available' if status['gemini_available'] else 'Not configured'}")
        print(f"   Conversation turns: {status['conversation_turns']}")
        print(f"   Persistent memories: {status['memory_count']}")

        wsl_stat = wsl.get_status()
        print(f"🐧 WSL Status: {'Running' if wsl_stat.get('running') else 'Standby'} ({wsl_stat.get('default_distro', 'Unknown')})")

        cpu = psutil.cpu_percent(interval=0.5)
        ram = psutil.virtual_memory()
        print(f"💻 System: CPU {cpu}%, RAM {ram.percent}% ({ram.used//1024**3}/{ram.total//1024**3} GB)")
        return

    print(RAM_BANNER)
    print(f"  👤 Primary User : {config.USER_TITLE} {config.USER_NAME}")
    print(f"  ✨ Assistant    : {config.ASSISTANT_NAME}")
    print(f"  📢 Voice Mode   : Always-Listening (No wake word required)")
    print(f"  🐧 WSL Distro   : {config.WSL_DEFAULT_DISTRO}")
    print(f"  🧠 AI Brain     : Ollama ({config.OLLAMA_MODEL}) → Gemini ({config.GEMINI_MODEL}) fallback")
    print(f"  🔄 Auto-Startup : {'Enabled' if is_startup_enabled() else 'Disabled (run --setup-startup to enable)'}")
    print("═" * 70)
    print()

    # Check dependencies before starting
    if not check_dependencies():
        print("\n❌ Critical dependencies missing. Run with --check for details.")
        print("   Continuing anyway - some features may not work...")
        print()

    # Automatically ensure startup is configured if enabled in settings
    if config.SETTINGS.get("auto_start_on_logon", True) and not is_startup_enabled():
        configure_windows_startup(enable=True)

    # Start RAM core engine
    core.start(start_gui=args.gui)


if __name__ == "__main__":
    main()