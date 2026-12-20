#!/usr/bin/env python
"""
RAM Full Integration Test
Tests the complete pipeline: Speech → Brain → Tools → TTS
"""

import sys
import os

# Force UTF-8
if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

def test_config():
    print("\n[TEST] Configuration System")
    import config
    print(f"  Assistant: {config.ASSISTANT_NAME}")
    print(f"  User: {config.USER_TITLE} {config.USER_NAME}")
    print(f"  Ollama Model: {config.OLLAMA_MODEL}")
    print(f"  Gemini Model: {config.GEMINI_MODEL}")
    print(f"  WSL Distro: {config.WSL_DEFAULT_DISTRO}")
    print(f"  Wake Word: {config.DEFAULT_WAKE_WORD}")
    print(f"  Languages loaded: {len(config.LANGUAGES) if hasattr(config, 'LANGUAGES') else 'N/A'}")
    assert config.ASSISTANT_NAME == "RAM"
    assert config.OLLAMA_MODEL
    print("  ✅ PASS")

def test_languages():
    print("\n[TEST] Language & Slang System")
    import languages
    # Test active language
    active = languages.get_active_language()
    print(f"  Active: {active['name']} ({active['id']})")
    print(f"  STT Code: {active['stt_code']}")
    print(f"  TTS Code: {active['tts_code']}")
    
    # Test language switching
    result = languages.set_active_language("hindi")
    assert result is not None
    print(f"  Switched to: {result['name']} ({result['native_name']})")
    
    # Test slang detection
    slang = languages.detect_slang("kya bolti public, scene kya hai")
    assert slang is not None
    print(f"  Slang detected: {slang['name']}")
    
    # Test script detection
    script = languages.detect_script_language("नमस्ते दुनिया")
    assert script == "hi"
    print(f"  Script detected: {script}")
    
    # Reset to english
    languages.set_active_language("english")
    print("  ✅ PASS")

def test_memory():
    print("\n[TEST] Persistent Memory")
    from memory_store import memory
    test_content = "RAM temporary integration test memory"

    # Test remember
    result = memory.remember(test_content)
    assert result == True
    print(f"  Remembered: True")
    
    # Test duplicate
    result = memory.remember(test_content)
    assert result == False
    print(f"  Duplicate rejected: False")
    
    # Test get_all
    memories = memory.get_all()
    assert len(memories) >= 1
    print(f"  Memories stored: {len(memories)}")
    
    # Test search
    results = memory.search("integration")
    assert len(results) >= 1
    print(f"  Search results: {len(results)}")
    
    # Test forget
    test_matches = memory.search("RAM temporary integration test memory")
    if test_matches:
        result = memory.forget(test_matches[0]['id'])
        assert result == True
        print(f"  Forgotten: True")
    
    print("  ✅ PASS")

def test_security():
    print("\n[TEST] Security Manager")
    from security_manager import security
    
    # Test safe command
    safe, reason = security.is_safe_to_execute("echo hello")
    assert safe == True
    print(f"  Safe command: {safe} ({reason})")
    
    # Test destructive command
    safe, reason = security.is_safe_to_execute("rm -rf /home/user")
    assert safe == False
    print(f"  Destructive blocked: {safe} ({reason})")
    
    # Test credential redaction
    text = "api_key=sk-1234567890abcdef password=secret123"
    redacted = security.redact_credentials(text)
    assert "REDACTED" in redacted
    print(f"  Credential redaction: {redacted[:50]}...")
    
    print("  ✅ PASS")

def test_wsl():
    print("\n[TEST] WSL Bridge")
    from wsl_bridge import wsl
    
    status = wsl.get_status()
    print(f"  WSL Available: {status.get('available')}")
    print(f"  WSL Running: {status.get('running')}")
    print(f"  Default Distro: {status.get('default_distro')}")
    print(f"  Kernel: {status.get('kernel')}")
    print(f"  User: {status.get('user')}")
    
    # Test path conversion
    win_path = wsl.path_to_windows("/mnt/c/Users/Test/file.txt")
    assert "C:\\Users\\Test\\file.txt" in win_path
    print(f"  WSL→Win: {win_path}")
    
    wsl_path = wsl.path_to_wsl("C:\\Users\\Test\\file.txt")
    assert "/mnt/c/Users/Test/file.txt" == wsl_path
    print(f"  Win→WSL: {wsl_path}")
    
    print("  ✅ PASS")

def test_ollama():
    print("\n[TEST] Ollama Client")
    from ollama_client import OllamaClient
    
    client = OllamaClient()
    status = client.get_status()
    print(f"  Host: {status['host']}")
    print(f"  Current Model: {status['current_model']}")
    print(f"  Available Models: {len(status['available_models'])}")
    for m in status['available_models'][:3]:
        print(f"    - {m}")
    
    if status['available_models']:
        # Test simple query
        response = client.ask("Say 'Ollama working' and nothing else")
        print(f"  Test response: {response[:60]}...")
        assert len(response) > 0
        print("  ✅ PASS")
    else:
        print("  ⚠️  SKIP - No models available")
    
def test_brain():
    print("\n[TEST] AI Brain (Ollama → Gemini)")
    from ai_brain import brain, ask_ai
    
    status = brain.get_status()
    print(f"  Active Engine: {status['active_engine']}")
    print(f"  Active Model: {status['active_model']}")
    print(f"  Ollama Status: {status['ollama_status']['current_model']}")
    print(f"  Gemini Available: {status['gemini_available']}")
    print(f"  Memory Count: {status['memory_count']}")
    
    # Test simple query (non-voice)
    response = brain.ask("What is 2+2? Answer briefly.", speak_output=False)
    print(f"  Math test: {response[:80]}...")
    assert len(response) > 0
    
    print("  ✅ PASS")

def test_tools():
    print("\n[TEST] Autonomous Tools")
    from aishu_tools import (
        get_system_telemetry, check_network_connectivity, 
        get_live_weather, execute_stark_protocol,
        RAM_TOOLS
    )
    
    print(f"  Total tools registered: {len(RAM_TOOLS)}")
    for tool in RAM_TOOLS[:5]:
        print(f"    - {tool.__name__}")
    print(f"    ... and {len(RAM_TOOLS)-5} more")
    
    # Test telemetry
    telemetry = get_system_telemetry()
    print(f"  System telemetry: {telemetry[:80]}...")
    assert "CPU" in telemetry
    
    # Test network
    net = check_network_connectivity()
    print(f"  Network: {net[:60]}...")
    
    # Test weather
    weather = get_live_weather("Hyderabad")
    print(f"  Weather: {weather[:60]}...")
    
    # Test protocol
    protocol = execute_stark_protocol("daily_briefing")
    print(f"  Protocol: {protocol[:80]}...")
    
    print("  ✅ PASS")

def test_commands():
    print("\n[TEST] Command Dispatcher")
    from commands import execute_command
    
    # Test time command
    handled, cont, msg = execute_command("what time is it")
    assert handled == True
    print(f"  Time command: {msg[:60]}...")
    
    # Test weather
    handled, cont, msg = execute_command("weather in Hyderabad")
    assert handled == True
    print(f"  Weather command: {msg[:60]}...")
    
    # Test unknown (should route to AI)
    handled, cont, msg = execute_command("what is the meaning of life")
    assert handled == False  # Routes to AI brain
    print(f"  Unknown command correctly routed to AI: handled={handled}")
    
    # Test Stark protocol
    handled, cont, msg = execute_command("house party protocol")
    assert handled == True
    print(f"  Stark protocol: {msg[:60]}...")
    
    print("  ✅ PASS")

def test_tts():
    print("\n[TEST] Text-to-Speech Engine")
    from tts_engine import speak, tts
    
    # Test cleaning
    dirty = "**Bold** and *italic* and `code` and [link](http://example.com)"
    clean = tts.clean_text_for_speech(dirty)
    print(f"  Cleaned: {clean}")
    assert "*" not in clean and "`" not in clean and "http" not in clean
    
    # Test language detection
    hindi_text = "नमस्ते"
    has_indian = tts._contains_indian_script(hindi_text)
    assert has_indian == True
    print(f"  Indian script detection: {has_indian}")
    
    english_text = "Hello world"
    has_indian = tts._contains_indian_script(english_text)
    assert has_indian == False
    print(f"  English script detection: {has_indian}")
    
    print("  ✅ PASS (TTS output not played in test)")

def test_full_pipeline():
    print("\n[TEST] Full Pipeline Simulation")
    from ai_brain import brain
    from commands import execute_command
    from aishu_tools import analyze_screen
    
    # Simulate: Voice command → Commands → AI Brain → Tools
    test_commands = [
        ("what time is it", "local_command"),
        ("weather in Mumbai", "local_command"),
        ("run a speed test", "local_command"),
        ("what is quantum computing", "ai_brain"),
    ]
    
    for cmd, expected_route in test_commands:
        handled, cont, msg = execute_command(cmd)
        if expected_route == "local_command":
            assert handled == True, f"Command '{cmd}' should be handled locally"
            print(f"  ✅ '{cmd}' → Local handler")
        elif expected_route == "ai_brain":
            assert handled == False, f"Command '{cmd}' should route to AI"
            print(f"  ✅ '{cmd}' → AI Brain (routed correctly)")
    
    print("  ✅ PASS - Pipeline routing works correctly")

def main():
    print("=" * 60)
    print("RAM J.A.R.V.I.S. Mark X - Full Integration Test")
    print("=" * 60)
    
    tests = [
        test_config,
        test_languages,
        test_memory,
        test_security,
        test_wsl,
        test_ollama,
        test_brain,
        test_tools,
        test_commands,
        test_tts,
        test_full_pipeline,
    ]
    
    passed = 0
    failed = 0
    
    for test in tests:
        try:
            test()
            passed += 1
        except Exception as e:
            print(f"  ❌ FAIL: {e}")
            import traceback
            traceback.print_exc()
            failed += 1
    
    print("\n" + "=" * 60)
    print(f"RESULTS: {passed} passed, {failed} failed")
    if failed == 0:
        print("🎉 ALL INTEGRATION TESTS PASSED!")
        print("   RAM is fully integrated and ready for deployment.")
    else:
        print("⚠️  Some tests failed. Check output above.")
    print("=" * 60)
    
    return 0 if failed == 0 else 1

if __name__ == "__main__":
    sys.exit(main())