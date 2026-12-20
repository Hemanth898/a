"""
RAM Autonomous Cognitive Core — Mark X.

Architecture:
- Ollama is the primary AI engine (local-first, private).
- Gemini is the cloud fallback with full function/tool calling support.
- Language/slang adaptation, voice output, and security logging integrated.
- Persistent memory across sessions.
"""

import os
import re
from typing import Optional, Dict, Any, List

import config
import languages
from aishu_tools import RAM_TOOLS
from security_manager import security
from tts_engine import current_vocal_style, speak
from ollama_client import OllamaClient
from memory_store import memory


class RamBrain:
    """Singleton cognitive brain for the RAM desktop assistant."""

    def __init__(self):
        # Initialize Ollama as primary
        self.ollama = OllamaClient()
        self.primary_engine = "ollama"
        self.active_engine = "ollama"
        self.active_model = self.ollama.model

        # Initialize Gemini as fallback (with tool calling)
        self.client = None
        self.gemini_chat = None
        self.gemini_available = False
        self.active_lang_id = None
        self._conversation_turns = 0
        self._ollama_history = []
        self._max_history_messages = 12

        self.initialized = True
        self._init_gemini()
        self._log_startup()

    @staticmethod
    def process_ai_command(command: str) -> str:
        """Compatibility helper for code that calls this class method."""
        return brain.ask(command, speak_output=False)

    def _log_startup(self):
        message = (
            f"RAM Cognitive Core online. Primary: Ollama "
            f"({self.active_model}); Gemini fallback: "
            f"{'available' if self.gemini_available else 'not configured'}."
        )
        try:
            security.log_startup(message)
        except Exception:
            pass
        print(f"[RAM Brain] {message}")

    def _init_gemini(self):
        """Initialize Gemini only when a key is configured."""
        api_key = (
            getattr(config, "GEMINI_API_KEY", "")
            or os.getenv("GEMINI_API_KEY", "")
        )
        if not api_key:
            print("[RAM Brain] Gemini fallback disabled: no API key configured.")
            return

        try:
            from google import genai
            self.client = genai.Client(api_key=api_key)
            self.gemini_available = True
            print("[RAM Brain] Gemini fallback initialized with tool calling support.")
        except Exception as exc:
            self.client = None
            self.gemini_available = False
            self._log_error(f"Gemini initialization failed: {exc}", "BrainInit")

    def _get_system_instruction(self, query: str = "") -> str:
        """Build the assistant instruction with active language and slang."""
        active = languages.get_active_language()
        base = getattr(
            config,
            "RAM_SYSTEM_INSTRUCTION",
            "You are RAM, a helpful desktop personal assistant. "
            "Be accurate, concise, and clear. Never claim an action succeeded "
            "unless it actually did.",
        )

        lang_note = (
            f"\nActive Language: {active.get('name', 'English')} "
            f"({active.get('native_name', 'English')}). Respond naturally."
        )

        slang_note = ""
        if query:
            try:
                detected_slang = languages.detect_slang(query)
                if detected_slang:
                    slang_note = (
                        f"\nDetected Slang / Dialect: "
                        f"{detected_slang.get('name', 'unknown')}.\n"
                        f"Style Guide: {detected_slang.get('vibe', '')}"
                    )
            except Exception as exc:
                self._log_error(f"Slang detection failed: {exc}", "Language")

        vocal_style = current_vocal_style()
        vocal_note = ""
        if vocal_style == "soft":
            vocal_note = (
                "\nThe user's voice sounds soft or unhurried. Respond gently and "
                "at an unhurried pace; do not assume or state how the user feels."
            )
        elif vocal_style == "high_energy":
            vocal_note = (
                "\nThe user's voice sounds energetic. Be engaged and concise, "
                "without assuming or stating how the user feels."
            )

        return f"{base}{lang_note}{slang_note}{vocal_note}"

    def _build_ollama_prompt(self, query: str) -> str:
        """Build a prompt for the existing OllamaClient.ask(prompt) interface."""
        system_instruction = self._get_system_instruction(query)
        saved_memories = memory.get_all()[:50]

        if saved_memories:
            memory_context = "\n".join(
                f"- {item['content']}" for item in saved_memories
            )
            system_instruction += (
                "\n\nPERSISTENT USER MEMORIES:\n"
                + memory_context
                + "\nUse these memories when relevant. "
                "Do not invent additional personal information."
            )

        history = self._ollama_history[-self._max_history_messages:]

        sections = [
            "SYSTEM INSTRUCTIONS:\n" + system_instruction,
            "\nCONVERSATION:",
        ]

        for item in history:
            sections.append(f"{item['role'].upper()}: {item['content']}")

        sections.append(f"USER: {query}")
        sections.append("ASSISTANT:")
        return "\n\n".join(sections)

    def _handle_memory_command(self, query) -> Optional[str]:
        """Save or delete memories when explicitly requested."""

        save_match = re.match(
            r"^(?:please\s+)?remember(?:\s+that|\s+this)?\s*[:,-]?\s*(.+)$",
            query,
            re.IGNORECASE
        )

        if save_match:
            content = save_match.group(1).strip()

            if memory.remember(content):
                return f"I have saved this to persistent memory: {content}"

            return "I already have that information in persistent memory."

        forget_match = re.match(
            r"^(?:please\s+)?(?:forget|delete)\s+memory\s+(\d+)$",
            query,
            re.IGNORECASE
        )

        if forget_match:
            memory_id = int(forget_match.group(1))

            if memory.forget(memory_id):
                return f"Memory {memory_id} has been deleted."

            return f"I could not find memory {memory_id}."

        return None

    def _ask_ollama(self, query: str) -> str:
        """Ask the local Ollama model and preserve multi-turn context."""
        prompt = self._build_ollama_prompt(query)
        response = self.ollama.ask(prompt)

        if isinstance(response, str):
            answer = response.strip()
        elif isinstance(response, dict):
            answer = str(
                response.get("response")
                or response.get("message", {}).get("content", "")
                or ""
            ).strip()
        else:
            answer = str(getattr(response, "response", "") or "").strip()

        if not answer:
            raise RuntimeError("Ollama returned an empty response.")

        self._ollama_history.extend(
            [
                {"role": "user", "content": query},
                {"role": "assistant", "content": answer},
            ]
        )
        self._ollama_history = self._ollama_history[
            -self._max_history_messages:
        ]
        self._conversation_turns += 1
        self.active_engine = "ollama"
        self.active_model = self.ollama.model
        return answer

    def _create_gemini_chat(self, query_context: str = ""):
        """Create a fresh Gemini chat session for fallback processing with tools."""
        if not self.client:
            raise RuntimeError("Gemini client is not initialized.")

        from google.genai import types

        max_tokens = getattr(config, "GEMINI_MAX_TOKENS", 4096)
        gemini_model = (
            getattr(config, "GEMINI_MODEL", None)
            or os.getenv("GEMINI_MODEL")
            or "gemini-2.5-flash"
        )

        generation_config = types.GenerateContentConfig(
            system_instruction=self._get_system_instruction(query_context),
            max_output_tokens=max_tokens,
            temperature=0.7,
            top_p=0.9,
            tools=RAM_TOOLS,
        )

        self.gemini_chat = self.client.chats.create(
            model=gemini_model,
            config=generation_config,
        )
        self.active_engine = "gemini"
        self.active_model = gemini_model
        return self.gemini_chat

    def _ask_gemini(self, query: str) -> str:
        """Use Gemini as the fallback when local Ollama fails. Supports tool calling."""
        if not self.gemini_available or not self.client:
            raise RuntimeError("Gemini fallback is not available.")

        gemini_query = query
        vocal_style = current_vocal_style()
        if vocal_style == "soft":
            gemini_query += (
                "\n\n[For this reply, use a gentle, unhurried style. This is only "
                "a vocal-delivery cue; do not assume or state the user's mood.]"
            )
        elif vocal_style == "high_energy":
            gemini_query += (
                "\n\n[For this reply, be engaged and concise. This is only a "
                "vocal-delivery cue; do not assume or state the user's mood.]"
            )

        if self.gemini_chat is None:
            self._create_gemini_chat(query)

        try:
            response = self.gemini_chat.send_message(gemini_query)
        except Exception:
            # Recreate the session once in case the previous chat expired.
            self.gemini_chat = None
            self._create_gemini_chat(query)
            response = self.gemini_chat.send_message(gemini_query)

        # Handle function calls if any
        answer = self._process_gemini_response(response)

        if not answer:
            raise RuntimeError("Gemini returned an empty response.")

        self._conversation_turns += 1
        self.active_engine = "gemini"
        return answer

    def _process_gemini_response(self, response) -> str:
        """Process Gemini response, handling function calls automatically."""
        from google.genai import types

        # Check for function calls
        if hasattr(response, 'candidates') and response.candidates:
            candidate = response.candidates[0]
            if hasattr(candidate, 'content') and candidate.content:
                parts = candidate.content.parts if hasattr(candidate.content, 'parts') else []
                for part in parts:
                    if hasattr(part, 'function_call') and part.function_call:
                        # Execute the function call
                        func_name = part.function_call.name
                        func_args = dict(part.function_call.args) if part.function_call.args else {}
                        
                        # Find and execute the tool
                        tool_func = None
                        for tool in RAM_TOOLS:
                            if tool.__name__ == func_name:
                                tool_func = tool
                                break
                        
                        if tool_func:
                            try:
                                result = tool_func(**func_args)
                                # Send function response back to Gemini
                                func_response = types.Part.from_function_response(
                                    name=func_name,
                                    response={"result": result}
                                )
                                # Continue conversation with function result
                                response = self.gemini_chat.send_message([func_response])
                                # Recursively process the new response
                                return self._process_gemini_response(response)
                            except Exception as e:
                                self._log_error(f"Tool {func_name} execution failed: {e}", "ToolExecution")
                                return f"Tool execution failed: {e}"

        # Return text response
        answer = (getattr(response, "text", None) or "").strip()
        return answer

    def _log_error(self, message: str, context: str):
        try:
            security.log_error(str(message)[:500], context=context)
        except Exception:
            print(f"[RAM {context}] {message}")

    def _finish_response(
        self, query: str, answer: str, speak_output: bool
    ) -> str:
        """Log and optionally speak a successful answer."""
        try:
            security.log_voice(f"User: {query}")
            security.log_command(query, result_summary=answer)
        except Exception as exc:
            self._log_error(f"Conversation logging failed: {exc}", "Logging")

        if speak_output:
            try:
                speak(answer)
            except Exception as exc:
                self._log_error(f"Text-to-speech failed: {exc}", "TTS")

        return answer

    def ask(self, query: str, speak_output: bool = True) -> str:
        """
        Process a request using Ollama first and Gemini second.

        Ollama is always attempted first. Gemini is only contacted if the
        local request fails and a Gemini API key/client is available.
        """
        if not isinstance(query, str) or not query.strip():
            return "Please provide a command."

        query = query.strip()
        memory_response = self._handle_memory_command(query)

        if memory_response is not None:
            return self._finish_response(
                query, memory_response, speak_output
            )

        # Rebuild Ollama history when the user changes the active language.
        try:
            current_lang_id = languages.get_active_language().get("id")
            if (
                self.active_lang_id is not None
                and current_lang_id != self.active_lang_id
            ):
                self._ollama_history.clear()
                self.gemini_chat = None
            self.active_lang_id = current_lang_id
        except Exception as exc:
            self._log_error(f"Language context check failed: {exc}", "Language")

        print(
            f"[RAM | Ollama → Gemini fallback] "
            f"Processing: {query!r}"
        )

        # 1. Primary: local Ollama.
        try:
            answer = self._ask_ollama(query)
            print(f"[RAM Brain] Response generated by Ollama ({self.active_model}).")
            return self._finish_response(query, answer, speak_output)
        except Exception as ollama_error:
            self._log_error(
                f"Ollama request failed: {ollama_error}",
                "AskOllama",
            )
            print(f"[RAM Brain] Ollama unavailable: {ollama_error}")

        # 2. Fallback: Gemini, only if configured.
        if self.gemini_available:
            try:
                answer = self._ask_gemini(query)
                print("[RAM Brain] Response generated by Gemini fallback with tools.")
                return self._finish_response(query, answer, speak_output)
            except Exception as gemini_error:
                self._log_error(
                    f"Gemini fallback failed: {gemini_error}",
                    "AskGemini",
                )

        message = (
            "I couldn't reach the local Ollama model, and the Gemini "
            "fallback is unavailable or failed. Check that Ollama is running, "
            f"the model '{self.ollama.model}' is installed, "
            "and the Ollama client configuration is correct."
        )

        if speak_output:
            try:
                speak(message)
            except Exception:
                pass
        return message

    def reset_conversation(self):
        """Clear RAM's local and cloud conversation context."""
        self._ollama_history.clear()
        self.gemini_chat = None
        self._conversation_turns = 0

        message = "Conversational memory cleared. Starting a fresh session."
        try:
            speak(message)
        except Exception as exc:
            self._log_error(f"Reset announcement failed: {exc}", "TTS")
        return message

    def get_status(self) -> Dict[str, Any]:
        """Get brain status information."""
        return {
            "primary_engine": self.primary_engine,
            "active_engine": self.active_engine,
            "active_model": self.active_model,
            "ollama_status": self.ollama.get_status(),
            "gemini_available": self.gemini_available,
            "conversation_turns": self._conversation_turns,
            "memory_count": len(memory.get_all()),
        }


# Global singleton
brain = RamBrain()


def ask_ai(query: str, speak_output: bool = True) -> str:
    """Engine-neutral entry point for RAM cognition."""
    return brain.ask(query, speak_output=speak_output)


def ask_gemini(query: str, speak_output: bool = True) -> str:
    """
    Backward-compatible entry point.

    Despite the legacy function name, Ollama is now the primary engine and
    Gemini is only used as a fallback with full tool calling.
    """
    return brain.ask(query, speak_output=speak_output)