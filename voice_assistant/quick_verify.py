#!/usr/bin/env python
"""
RAM Quick Verification - Fast syntax and import check
"""

import sys
if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

def test_imports():
    print("Testing all module imports...")
    modules = [
        "config", "core_engine", "ai_brain", "ollama_client",
        "commands", "aishu_tools", "speech_listener", "tts_engine",
        "tray_app", "session_watcher", "security_manager",
        "memory_store", "languages", "wsl_bridge", "startup_manager", "aishu_gui"
    ]
    
    for mod in modules:
        try:
            __import__(mod)
            print(f"  ✅ {mod}")
        except Exception as e:
            print(f"  ❌ {mod}: {e}")
            return False
    return True

def test_key_functions():
    print("\nTesting key functions...")
    
    # Config
    import config
    assert config.ASSISTANT_NAME == "RAM"
    assert config.OLLAMA_MODEL == "qwen2.5:3b"
    assert config.GEMINI_MODEL == "gemini-2.5-flash"
    print("  ✅ Config values")
    
    # Languages
    import languages
    active = languages.get_active_language()
    assert active['id'] == 'english'
    result = languages.set_active_language("hindi")
    assert result['id'] == 'hindi'
    languages.set_active_language("english")
    slang = languages.detect_slang("kya scene hai")
    assert slang is not None
    print("  ✅ Languages & slang")
    
    # Memory
    from memory_store import memory
    memory.clear()
    assert memory.remember("test") == True
    assert memory.remember("test") == False
    memories = memory.get_all()
    assert len(memories) >= 1
    memory.forget(memories[0]['id'])
    print("  ✅ Memory store")
    
    # Security
    from security_manager import security
    safe, _ = security.is_safe_to_execute("echo hello")
    assert safe == True
    safe, _ = security.is_safe_to_execute("rm -rf /")
    assert safe == False
    redacted = security.redact_credentials("api_key=secret123")
    assert "REDACTED" in redacted
    print("  ✅ Security manager")
    
    # WSL Bridge
    from wsl_bridge import wsl
    status = wsl.get_status()
    assert 'available' in status
    win = wsl.path_to_windows("/mnt/c/Users/test")
    assert "C:\\Users\\test" in win
    wsl_path = wsl.path_to_wsl("C:\\Users\\test")
    assert "/mnt/c/Users/test" == wsl_path
    print("  ✅ WSL bridge")
    
    # Ollama Client
    from ollama_client import OllamaClient
    client = OllamaClient()
    status = client.get_status()
    assert status['current_model'] == 'qwen2.5:3b'
    print("  ✅ Ollama client")
    
    # AI Brain
    from ai_brain import brain
    status = brain.get_status()
    assert status['primary_engine'] == 'ollama'
    assert status['active_engine'] in ('ollama', 'gemini')
    print("  ✅ AI Brain")
    
    # Tools
    from aishu_tools import RAM_TOOLS
    assert len(RAM_TOOLS) >= 30
    tool_names = [t.__name__ for t in RAM_TOOLS]
    expected = ['get_system_telemetry', 'execute_wsl_command', 'analyze_screen', 'execute_stark_protocol']
    for e in expected:
        assert e in tool_names, f"Missing tool: {e}"
    print("  ✅ Autonomous tools (31 registered)")
    
    # Commands
    from commands import execute_command
    handled, cont, msg = execute_command("what time is it")
    assert handled == True
    handled, cont, msg = execute_command("house party protocol")
    assert handled == True
    handled, cont, msg = execute_command("unknown command xyz123")
    assert handled == False  # Routes to AI
    print("  ✅ Command dispatcher")
    
    # TTS
    from tts_engine import tts
    clean = tts.clean_text_for_speech("**bold** and *italic*")
    assert "*" not in clean
    assert tts._contains_indian_script("नमस्ते") == True
    assert tts._contains_indian_script("hello") == False
    print("  ✅ TTS engine")
    
    # Core Engine
    from core_engine import core
    assert hasattr(core, 'start')
    assert hasattr(core, 'stop')
    assert hasattr(core, 'process_command')
    print("  ✅ Core engine")
    
    return True

def test_file_structure():
    print("\nVerifying file structure...")
    import os
    required_files = [
        "main.py", "config.py", "core_engine.py", "ai_brain.py",
        "ollama_client.py", "commands.py", "aishu_tools.py",
        "speech_listener.py", "tts_engine.py", "tray_app.py",
        "session_watcher.py", "security_manager.py", "memory_store.py",
        "languages.py", "wsl_bridge.py", "startup_manager.py",
        "aishu_gui.py", "requirements.txt", ".env.example", "README.md"
    ]
    
    for f in required_files:
        path = os.path.join(os.path.dirname(__file__), f)
        if os.path.exists(path):
            print(f"  ✅ {f}")
        else:
            print(f"  ❌ {f} - MISSING")
            return False
    return True

def main():
    print("=" * 60)
    print("RAM J.A.R.V.I.S. Mark X - Quick Verification")
    print("=" * 60)
    
    all_pass = True
    all_pass &= test_file_structure()
    all_pass &= test_imports()
    all_pass &= test_key_functions()
    
    print("\n" + "=" * 60)
    if all_pass:
        print("🎉 ALL VERIFICATIONS PASSED!")
        print("   System is fully integrated and ready.")
    else:
        print("❌ SOME CHECKS FAILED")
    print("=" * 60)
    return 0 if all_pass else 1

if __name__ == "__main__":
    sys.exit(main())