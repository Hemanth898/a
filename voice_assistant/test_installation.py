#!/usr/bin/env python
"""
RAM Installation Test Script
Run this to verify all components are working correctly.
"""

import sys
import subprocess
import importlib

# Force UTF-8 output on Windows
if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

def test_import(module_name, package_name=None):
    """Test if a module can be imported."""
    try:
        importlib.import_module(module_name)
        print(f"[OK] {module_name}")
        return True
    except ImportError as e:
        print(f"[FAIL] {module_name} - {e}")
        return False

def test_command(cmd, description):
    """Test a shell command."""
    try:
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=10)
        if result.returncode == 0:
            print(f"[OK] {description}")
            return True
        else:
            print(f"[FAIL] {description} - {result.stderr.strip()}")
            return False
    except Exception as e:
        print(f"[FAIL] {description} - {e}")
        return False

def main():
    print("=" * 60)
    print("RAM Installation Test")
    print("=" * 60)
    
    all_passed = True
    
    # Test Python version
    print(f"\nPython Version: {sys.version.split()[0]}")
    if sys.version_info < (3, 10):
        print("  [WARN] Python 3.10+ recommended")
    
    # Test core dependencies
    print("\nCore Dependencies:")
    deps = [
        ("speech_recognition", "SpeechRecognition"),
        ("pyttsx3", "pyttsx3"),
        ("gtts", "gTTS"),
        ("pygame", "pygame"),
        ("google.genai", "google-genai"),
        ("dotenv", "python-dotenv"),
        ("psutil", "psutil"),
        ("PIL", "Pillow"),
        ("wikipedia", "wikipedia"),
        ("requests", "requests"),
        ("pystray", "pystray"),
        ("pyperclip", "pyperclip"),
        ("screen_brightness_control", "screen-brightness-control"),
        ("speedtest", "speedtest-cli"),
        ("plyer", "plyer"),
    ]
    
    for module, package in deps:
        if not test_import(module, package):
            all_passed = False
    
    # Test Windows-specific
    print("\nWindows Integration:")
    if not test_import("win32com.client", "pywin32"):
        all_passed = False
    if not test_import("win32api", "pywin32"):
        all_passed = False
    if not test_import("win32gui", "pywin32"):
        all_passed = False
    if not test_import("win32ts", "pywin32"):
        all_passed = False
    
    # Test Ollama
    print("\nOllama Local AI:")
    if not test_command("ollama --version", "Ollama CLI"):
        all_passed = False
    else:
        # Check if server is running
        if not test_command("curl -s http://localhost:11434/api/tags", "Ollama Server"):
            print("   [INFO] Start server with: ollama serve")
            all_passed = False
        else:
            # Check model
            result = subprocess.run("curl -s http://localhost:11434/api/tags", shell=True, capture_output=True, text=True)
            if "qwen2.5:3b" in result.stdout:
                print("[OK] Model 'qwen2.5:3b' available")
            else:
                print("[WARN] Model 'qwen2.5:3b' not found - run: ollama pull qwen2.5:3b")
    
    # Test WSL
    print("\nUbuntu WSL:")
    if not test_command("wsl --version", "WSL 2 installed"):
        all_passed = False
    else:
        result = subprocess.run("wsl -l -q", shell=True, capture_output=True, text=True)
        distros = result.stdout.strip().split('\n')
        print(f"   Available distros: {', '.join(d for d in distros if d)}")
        if "Ubuntu-26.04" in distros or "Ubuntu" in distros:
            print("[OK] Ubuntu distro found")
        else:
            print("[WARN] No Ubuntu distro found")
    
    # Test Microphone
    print("\nMicrophone:")
    try:
        import speech_recognition as sr
        mics = sr.Microphone.list_microphone_names()
        if mics:
            print(f"[OK] {len(mics)} microphone(s) detected")
            for i, mic in enumerate(mics[:3]):
                print(f"   [{i}] {mic}")
        else:
            print("[FAIL] No microphones detected")
            all_passed = False
    except Exception as e:
        print(f"[FAIL] Microphone test failed: {e}")
        all_passed = False
    
    # Test TTS
    print("\nText-to-Speech:")
    try:
        import win32com.client
        voice = win32com.client.Dispatch("SAPI.SpVoice")
        voices = voice.GetVoices()
        print(f"[OK] SAPI voices available: {voices.Count}")
        for i in range(min(3, voices.Count)):
            v = voices.Item(i)
            print(f"   - {v.GetDescription()}")
    except Exception as e:
        print(f"[FAIL] TTS test failed: {e}")
        all_passed = False
    
    # Test RAM modules
    print("\nRAM Modules:")
    aishu_modules = [
        "config", "core_engine", "ai_brain", "ollama_client",
        "commands", "aishu_tools", "speech_listener", "tts_engine",
        "tray_app", "session_watcher", "security_manager",
        "memory_store", "languages", "wsl_bridge", "startup_manager", "aishu_gui"
    ]
    for mod in aishu_modules:
        if not test_import(mod):
            all_passed = False
    
    # Summary
    print("\n" + "=" * 60)
    if all_passed:
        print("[SUCCESS] ALL TESTS PASSED! RAM is ready to run.")
        print("   Run: python main.py")
    else:
        print("[WARN] SOME TESTS FAILED. Check output above.")
        print("   Run: pip install -r requirements.txt")
        print("   Then: ollama serve && ollama pull qwen2.5:3b")
    print("=" * 60)
    
    return 0 if all_passed else 1

if __name__ == "__main__":
    sys.exit(main())