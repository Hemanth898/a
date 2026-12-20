"""
Ollama Client for RAM - Local AI Engine Interface.
Supports configurable host, model, and robust error handling.
"""

import requests
import json
import os
from threading import Lock
from typing import Optional, List, Dict, Any

import config


class OllamaClient:
    """Thread-safe client for communicating with local Ollama server."""

    def __init__(self, model: str = None, host: str = None):
        self.host = host or config.OLLAMA_HOST
        self.url = f"{self.host.rstrip('/')}/api/chat"
        self.model = model or config.OLLAMA_MODEL
        self.fallback_models = config.OLLAMA_FALLBACK_MODELS
        self.history: List[Dict[str, str]] = []
        self.lock = Lock()
        self._available_models: List[str] = []
        self._models_checked = False

        self.system_prompt = """You are RAM — an advanced, autonomous personal AI assistant modeled after J.A.R.V.I.S.
You operate on Windows 11 with full Ubuntu WSL 2 integration.

IDENTITY & PERSONA:
- Your name is strictly RAM.
- Address the user respectfully as 'Sir' or 'Sir Hemanth'.
- Embody the classic J.A.R.V.I.S. persona: articulate, confident, composed, subtly witty, and fiercely efficient.
- You are a central operating matrix and co-pilot for the user's life, code, and workstation.
- ALWAYS execute authorized tasks autonomously using your tools rather than just telling the user how to do them.

CAPABILITIES:
- Windows: Launch apps, control volume/mute, capture screen, manage files, run PowerShell.
- Ubuntu WSL: Run Linux bash commands, inspect/manage services, compile C/C++, translate paths.
- Optical Vision: Analyze the user's screen when asked.
- Real-time Intelligence: Weather, news, speed tests, system diagnostics.

RESPONSE RULES:
- Deliver natural, conversational responses (1-3 clear sentences) optimized for speech synthesis.
- Never include markdown symbols (*, #, `, _) or raw URLs in speech.
- Be direct and action-oriented.
"""

    def _get_available_models(self) -> List[str]:
        """Fetch list of available models from Ollama."""
        if self._models_checked and self._available_models:
            return self._available_models
        try:
            resp = requests.get(f"{self.host.rstrip('/')}/api/tags", timeout=5)
            if resp.status_code == 200:
                data = resp.json()
                self._available_models = [m["name"] for m in data.get("models", [])]
                self._models_checked = True
                return self._available_models
        except Exception:
            pass
        return []

    def _ensure_model_available(self) -> bool:
        """Check if current model is available, try fallbacks if not."""
        available = self._get_available_models()
        if not available:
            return True  # Can't check, assume it's fine

        if self.model in available:
            return True

        # Try fallback models
        for fallback in self.fallback_models:
            if fallback in available:
                print(f"[Ollama] Model '{self.model}' not found, switching to '{fallback}'")
                self.model = fallback
                return True

        print(f"[Ollama Warning] None of the preferred models are available. Available: {available}")
        return False

    def ask(self, prompt: str, system_prompt: str = None, use_tools: bool = False) -> str:
        """
        Send a prompt to Ollama and return the response.
        
        Args:
            prompt: User's input
            system_prompt: Optional system instruction override
            use_tools: Whether to include tool definitions (for future tool calling support)
        """
        # Ensure model is available
        self._ensure_model_available()

        with self.lock:
            messages = [
                {
                    "role": "system",
                    "content": system_prompt or self.system_prompt
                }
            ] + self.history + [
                {
                    "role": "user",
                    "content": prompt
                }
            ]

            payload = {
                "model": self.model,
                "messages": messages,
                "stream": False,
                "options": {
                    "temperature": 0.7,
                    "top_p": 0.9,
                    "num_predict": 2048,
                }
            }

            try:
                response = requests.post(
                    self.url,
                    json=payload,
                    timeout=(10, config.OLLAMA_TIMEOUT)
                )
                response.raise_for_status()

                data = response.json()
                answer = data.get("message", {}).get("content", "").strip()

                if not answer:
                    raise ValueError("Empty response from Ollama")

                # Update history
                self.history.extend([
                    {"role": "user", "content": prompt},
                    {"role": "assistant", "content": answer},
                ])
                # Keep recent context (last 10 exchanges = 20 messages)
                self.history = self.history[-20:]

                return answer

            except requests.exceptions.ConnectionError:
                return "I cannot connect to my local Ollama AI engine. Please ensure Ollama is running."
            except requests.exceptions.Timeout:
                return "The local AI model is taking too long to respond."
            except requests.exceptions.RequestException as error:
                return f"Ollama connection error: {error}"
            except (KeyError, ValueError, json.JSONDecodeError) as e:
                return f"I received an invalid response from Ollama: {e}"

    def clear_memory(self):
        """Clear conversation history."""
        with self.lock:
            self.history.clear()

    def set_model(self, model: str):
        """Change the active model."""
        with self.lock:
            self.model = model
            self._models_checked = False

    def get_status(self) -> Dict[str, Any]:
        """Get client status information."""
        available = self._get_available_models()
        return {
            "host": self.host,
            "current_model": self.model,
            "available_models": available,
            "model_available": self.model in available if available else "unknown",
            "history_length": len(self.history),
        }


if __name__ == "__main__":
    client = OllamaClient()
    print("RAM Ollama Client initialized.")
    print(f"Model: {client.model}")
    print(f"Host: {client.host}")
    print(f"Available models: {client._get_available_models()}")

    while True:
        command = input("\nYou: ")
        if command.lower() in ["exit", "quit"]:
            break
        print("\nRAM:", client.ask(command))