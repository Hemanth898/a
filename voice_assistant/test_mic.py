"""
Quick microphone test script.
Run this to test if your microphone is recording and transcribing your speech properly.
"""

import sys

# Ensure UTF-8 console output
if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

import speech_recognition as sr

recognizer = sr.Recognizer()
recognizer.dynamic_energy_threshold = True

print("=" * 50)
print("🎤 MICROPHONE TEST")
print("=" * 50)

with sr.Microphone() as source:
    print("1. Calibrating room noise for 1 second...")
    recognizer.adjust_for_ambient_noise(source, duration=1.0)
    print(f"   Ambient energy threshold set to: {int(recognizer.energy_threshold)}")

    print("\n2. Speak something now (e.g., 'Hello testing 1 2 3')...")
    try:
        audio = recognizer.listen(source, timeout=6, phrase_time_limit=5)
        print("   Capturing done! Transcribing audio with Google...")
        text = recognizer.recognize_google(audio)
        print(f"\n✅ SUCCESS! Your microphone heard: \"{text}\"")
    except sr.WaitTimeoutError:
        print("\n⚠️ No speech detected within 6 seconds.")
    except sr.UnknownValueError:
        print("\n⚠️ Audio was recorded, but words could not be recognized.")
    except sr.RequestError as e:
        print(f"\n❌ Network or API error: {e}")
    except Exception as e:
        print(f"\n❌ Error: {e}")
