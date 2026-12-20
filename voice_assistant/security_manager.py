"""
RAM Security, Approval & Logging Subsystem.
Enforces least-privilege execution, checks for destructive operations,
redacts sensitive credentials, and maintains structured audit logs.
"""

import datetime
import os
import re
from pathlib import Path
from typing import Tuple, Optional

import config


class SecurityManager:
    """Manages command approvals, destructive operation guards, and secure logging."""

    DESTRUCTIVE_PATTERNS = [
        r"rm\s+-rf\s+[/~]",
        r"del\s+/[fF]\s+/[sS]\s+/[qQ]",
        r"format\s+[a-zA-Z]:",
        r"diskpart",
        r"drop\s+database",
        r"drop\s+table",
        r"truncate\s+table",
        r":\(\)\s*\{\s*:\s*\|\s*:\s*&\s*\}\s*;\s*:",   # fork bomb
        r"shutdown\s+/[sS]",
        r"Set-ExecutionPolicy\s+Unrestricted",
        r"reg\s+delete",
    ]

    CREDENTIAL_PATTERNS = [
        r"api[_-]?key\s*[:=]\s*['\"]?[\w\.-]+['\"]?",
        r"password\s*[:=]\s*['\"]?[^\s'\"]+['\"]?",
        r"secret\s*[:=]\s*['\"]?[^\s'\"]+['\"]?",
        r"bearer\s+[\w\.-]+",
        r"ghp_[a-zA-Z0-9]{36}",
    ]

    def __init__(self):
        self.logs_dir = config.LOGS_DIR
        self.logs_dir.mkdir(exist_ok=True)
        self.pending_approvals = {}

    def is_safe_to_execute(self, command: str) -> Tuple[bool, str]:
        """
        Validates if a command is safe to execute without explicit user approval.
        Returns (is_safe: bool, reason: str).
        """
        cmd_lower = command.lower()
        for pat in self.DESTRUCTIVE_PATTERNS:
            if re.search(pat, cmd_lower):
                return False, f"Potentially destructive operation detected: pattern '{pat}'"
        return True, "Safe operation"

    def redact_credentials(self, text: str) -> str:
        """Sanitizes text by masking API keys, tokens, and passwords."""
        sanitized = text
        for pat in self.CREDENTIAL_PATTERNS:
            sanitized = re.sub(pat, "[REDACTED_CREDENTIAL]", sanitized, flags=re.IGNORECASE)
        # Also redact GEMINI_API_KEY if present
        if config.GEMINI_API_KEY and len(config.GEMINI_API_KEY) > 8:
            sanitized = sanitized.replace(config.GEMINI_API_KEY, "[REDACTED_GEMINI_KEY]")
        return sanitized

    def log(self, category: str, message: str, level: str = "INFO"):
        """Appends a timestamped, sanitized entry to the appropriate log file."""
        ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
        safe_msg = self.redact_credentials(message.strip())
        entry = f"[{ts}] [{level}] {safe_msg}\n"

        log_file = self.logs_dir / f"{category}.log"
        try:
            with open(log_file, "a", encoding="utf-8") as f:
                f.write(entry)
        except Exception:
            pass

    def log_startup(self, details: str):
        self.log("startup", details)

    def log_wake(self, phrase: str):
        self.log("wake", f"Wake word trigger detected: {phrase}")

    def log_voice(self, transcript: str):
        self.log("voice", f"Transcribed speech: {transcript}")

    def log_command(self, cmd: str, result_summary: str = ""):
        summary = f" -> {result_summary[:120]}" if result_summary else ""
        self.log("commands", f"Executed: {cmd}{summary}")

    def log_wsl(self, cmd: str, status: str = "OK"):
        self.log("wsl", f"WSL command: {cmd} [{status}]")

    def log_error(self, err: str, context: str = ""):
        ctx = f" (Context: {context})" if context else ""
        self.log("errors", f"{err}{ctx}", level="ERROR")

    def log_recovery(self, event: str):
        self.log("recovery", event, level="WARNING")


# Global Singleton
security = SecurityManager()
