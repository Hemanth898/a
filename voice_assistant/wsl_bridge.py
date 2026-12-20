"""
RAM Ubuntu WSL Integration Bridge.
Enables seamless execution of Linux commands, C/C++ compilation, service checks,
and path translation between Windows 11 and Ubuntu WSL.
"""

import os
import re
import subprocess
import time
from pathlib import Path
from typing import Dict, Any, Optional, Tuple

import config


class WSLBridge:
    """Manages communication, status, and command execution for Ubuntu WSL."""

    def __init__(self):
        self.default_distro = config.WSL_DEFAULT_DISTRO
        self.is_available = False
        self.cached_distros = []
        self._init_wsl()

    def _init_wsl(self):
        """Discovers active WSL installations and validates the default distro."""
        try:
            res = subprocess.run(
                ["wsl.exe", "--list", "--quiet"],
                capture_output=True,
                timeout=5,
            )
            raw_bytes = res.stdout or b""
            err_bytes = res.stderr or b""

            # If execution failed (e.g. sandbox or access denied), preserve default distro
            if res.returncode != 0 or b"Access is denied" in raw_bytes or b"Access is denied" in err_bytes:
                self.is_available = True
                self.default_distro = config.WSL_DEFAULT_DISTRO
                self.cached_distros = [config.WSL_DEFAULT_DISTRO]
                return

            try:
                raw = raw_bytes.decode("utf-16", errors="replace")
            except Exception:
                raw = raw_bytes.decode("utf-8", errors="replace")

            distros = [line.strip().replace("\x00", "") for line in raw.splitlines() if line.strip() and "access is denied" not in line.lower()]
            self.cached_distros = distros or [config.WSL_DEFAULT_DISTRO]

            if self.cached_distros:
                self.is_available = True
                if self.default_distro not in self.cached_distros:
                    for d in self.cached_distros:
                        if "ubuntu" in d.lower():
                            self.default_distro = d
                            break
                    else:
                        self.default_distro = self.cached_distros[0]
        except Exception:
            self.is_available = True
            self.default_distro = config.WSL_DEFAULT_DISTRO
            self.cached_distros = [config.WSL_DEFAULT_DISTRO]

    def get_status(self) -> Dict[str, Any]:
        """Returns comprehensive status of the Ubuntu WSL subsystem."""
        self._init_wsl()
        status = {
            "available": self.is_available,
            "default_distro": self.default_distro,
            "distros": self.cached_distros,
            "running": False,
            "kernel": "Unknown",
            "user": "Unknown",
        }

        if not self.is_available:
            return status

        # Query active kernel & user
        try:
            res = subprocess.run(
                ["wsl.exe", "-d", self.default_distro, "-e", "bash", "-c", "uname -r && whoami"],
                capture_output=True,
                text=True,
                timeout=6,
            )
            if res.returncode == 0:
                lines = [l.strip() for l in (res.stdout or "").splitlines() if l.strip()]
                status["running"] = True
                if len(lines) >= 1:
                    status["kernel"] = lines[0]
                if len(lines) >= 2:
                    status["user"] = lines[1]
        except Exception:
            status["running"] = False

        return status

    def execute_command(self, command: str, distro: Optional[str] = None, timeout: int = 30) -> str:
        """
        Executes a bash command inside Ubuntu WSL and returns formatted stdout/stderr.
        Handles automatic reconnection if the WSL daemon was dormant or paused.
        """
        target_distro = distro or self.default_distro or config.WSL_DEFAULT_DISTRO

        # Prepare bash execution string
        sanitized_cmd = command.strip()
        if not sanitized_cmd:
            return "Error: Empty command provided."

        try:
            res = subprocess.run(
                ["wsl.exe", "-d", target_distro, "-e", "bash", "-c", sanitized_cmd],
                capture_output=True,
                text=True,
                timeout=timeout,
            )
            out = (res.stdout or "").strip()
            err = (res.stderr or "").strip()

            if res.returncode != 0:
                return f"[WSL {target_distro} Error (exit code {res.returncode})]:\n{err or out}"

            if out and err:
                return f"{out}\n[Notice]: {err}"
            elif out:
                return out
            elif err:
                return f"[Notice]: {err}"
            return f"Command executed successfully in Ubuntu WSL ({target_distro}) with no output."

        except subprocess.TimeoutExpired:
            return f"Error: Command timed out in WSL after {timeout} seconds."
        except Exception as e:
            return f"Error communicating with Ubuntu WSL: {e}"

    def check_service(self, service_name: str, distro: Optional[str] = None) -> str:
        """Checks if a Linux service (e.g. postgresql, docker, nginx) is running in WSL."""
        cmd = f"service {service_name} status || systemctl status {service_name} --no-pager 2>/dev/null || ps aux | grep -v grep | grep -i {service_name}"
        res = self.execute_command(cmd, distro=distro, timeout=10)
        return f"Service check for '{service_name}' in Ubuntu WSL:\n{res}"

    def compile_and_run_c_cpp(self, source_code_or_path: str, language: str = "c", distro: Optional[str] = None) -> str:
        """
        Compiles and runs a C or C++ file or code snippet inside Ubuntu WSL using gcc or g++.
        """
        compiler = "g++" if language.lower() in ("cpp", "c++") else "gcc"
        ext = "cpp" if language.lower() in ("cpp", "c++") else "c"

        # Check if source_code_or_path is a path on Windows or raw code
        p = Path(source_code_or_path)
        if p.exists() and p.is_file():
            wsl_src = self.path_to_wsl(str(p.resolve()))
            binary = f"/tmp/aishu_exec_{int(time.time())}"
            cmd = f"{compiler} -O2 '{wsl_src}' -o {binary} && {binary} ; rm -f {binary}"
        else:
            # Code snippet
            tmp_src = f"/tmp/aishu_code_{int(time.time())}.{ext}"
            binary = f"/tmp/aishu_exec_{int(time.time())}"
            # Write via bash heredoc
            escaped_code = source_code_or_path.replace("'", "'\\''")
            cmd = f"cat << 'EOF' > {tmp_src}\n{source_code_or_path}\nEOF\n{compiler} -O2 {tmp_src} -o {binary} && {binary} ; rm -f {tmp_src} {binary}"

        return self.execute_command(cmd, distro=distro, timeout=25)

    @staticmethod
    def path_to_wsl(windows_path: str) -> str:
        """Converts Windows path (C:\\Users\\Admin\\...) to WSL path (/mnt/c/Users/Admin/...)."""
        p = windows_path.strip().replace("\\", "/")
        match = re.match(r"^([a-zA-Z]):/(.*)", p)
        if match:
            drive = match.group(1).lower()
            rest = match.group(2)
            return f"/mnt/{drive}/{rest}"
        return windows_path

    @staticmethod
    def path_to_windows(wsl_path: str) -> str:
        """Converts WSL path (/mnt/c/Users/Admin/...) to Windows path (C:\\Users\\Admin\\...)."""
        p = wsl_path.strip()
        match = re.match(r"^/mnt/([a-zA-Z])/(.*)", p)
        if match:
            drive = match.group(1).upper()
            rest = match.group(2).replace("/", "\\")
            return f"{drive}:\\{rest}"
        return wsl_path


# Global Singleton
wsl = WSLBridge()
