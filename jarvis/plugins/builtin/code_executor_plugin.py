"""Code executor plugin - run Python code in sandbox."""
from __future__ import annotations
import asyncio
import logging
import sys
import traceback
import subprocess
import tempfile
import os
from typing import Any, Dict, List, Optional
from pathlib import Path

from core.plugin import BasePlugin, PluginManifest
from core.config import get_settings

logger = logging.getLogger(__name__)


class CodeExecutorPlugin(BasePlugin):
    """Execute Python code in a sandboxed environment."""
    
    def _create_manifest(self) -> PluginManifest:
        return PluginManifest(
            name="code_executor",
            version="1.0.0",
            description="Execute Python code safely",
            author="JARVIS",
            provides=[
                "code.execute", "code.execute_file", "code.install_package",
                "code.list_packages", "code.get_output"
            ],
            config_schema={
                "sandbox": {"type": "boolean", "default": True},
                "timeout_seconds": {"type": "integer", "default": 30},
                "allowed_imports": {"type": "array", "items": {"type": "string"}},
                "working_dir": {"type": "string", "default": "data/code"}
            },
            tags=["development", "code"]
        )
    
    async def initialize(self) -> bool:
        self.config = get_settings().code_executor
        self.sandbox = self.config.sandbox
        self.timeout = self.config.timeout_seconds
        self.allowed_imports = set(self.config.allowed_imports)
        self.working_dir = Path(self.config.working_dir).expanduser().resolve()
        self.working_dir.mkdir(parents=True, exist_ok=True)
        
        # Pre-install common packages
        self._ensure_packages(["numpy", "pandas", "requests", "matplotlib", "beautifulsoup4"])
        
        logger.info(f"Code executor initialized: {self.working_dir}")
        return True
    
    def _ensure_packages(self, packages: List[str]):
        """Ensure packages are installed."""
        for pkg in packages:
            try:
                __import__(pkg)
            except ImportError:
                try:
                    subprocess.run([sys.executable, "-m", "pip", "install", pkg, "-q"], 
                                 check=True, capture_output=True)
                except:
                    pass
    
    async def shutdown(self):
        pass
    
    def _create_sandbox_globals(self) -> Dict:
        """Create restricted globals for sandbox."""
        safe_builtins = {
            "print": print,
            "len": len,
            "range": range,
            "enumerate": enumerate,
            "zip": zip,
            "map": map,
            "filter": filter,
            "sum": sum,
            "min": min,
            "max": max,
            "abs": abs,
            "round": round,
            "sorted": sorted,
            "reversed": reversed,
            "list": list,
            "dict": dict,
            "set": set,
            "tuple": tuple,
            "str": str,
            "int": int,
            "float": float,
            "bool": bool,
            "isinstance": isinstance,
            "hasattr": hasattr,
            "getattr": getattr,
            "setattr": setattr,
            "type": type,
            "Exception": Exception,
            "ValueError": ValueError,
            "TypeError": TypeError,
            "KeyError": KeyError,
            "IndexError": IndexError,
        }
        
        return {
            "__builtins__": safe_builtins,
            "__name__": "__main__",
        }
    
    @BasePlugin.provides("code.execute", "Execute Python code")
    async def execute(self, code: str, timeout: int = None) -> Dict:
        """Execute Python code."""
        timeout = timeout or self.timeout
        
        # Check for dangerous patterns
        dangerous = ["__import__", "eval", "exec", "compile", "open", "os.", "sys.", "subprocess", 
                     "importlib", "globals", "locals", "vars", "dir", "getattr", "setattr",
                     "delattr", "__", "lambda", "yield from"]
        
        for pattern in dangerous:
            if pattern in code:
                return {"error": f"Potentially unsafe code pattern: {pattern}"}
        
        # Prepare execution
        globals_dict = self._create_sandbox_globals()
        
        # Add allowed modules
        allowed_modules = {
            "json": __import__("json"),
            "math": __import__("math"),
            "random": __import__("random"),
            "datetime": __import__("datetime"),
            "time": __import__("time"),
            "collections": __import__("collections"),
            "itertools": __import__("itertools"),
            "functools": __import__("functools"),
            "statistics": __import__("statistics"),
            "decimal": __import__("decimal"),
            "fractions": __import__("fractions"),
            "re": __import__("re"),
            "hashlib": __import__("hashlib"),
            "base64": __import__("base64"),
            "uuid": __import__("uuid"),
            "pathlib": __import__("pathlib"),
            "csv": __import__("csv"),
            "html": __import__("html"),
            "urllib.parse": __import__("urllib.parse"),
        }
        
        for name in self.allowed_imports:
            try:
                allowed_modules[name] = __import__(name)
            except:
                pass
        
        globals_dict.update(allowed_modules)
        
        # Capture stdout/stderr
        old_stdout = sys.stdout
        old_stderr = sys.stderr
        from io import StringIO
        stdout_capture = StringIO()
        stderr_capture = StringIO()
        
        try:
            sys.stdout = stdout_capture
            sys.stderr = stderr_capture
            
            # Execute with timeout
            async def run_code():
                exec(code, globals_dict)
            
            try:
                await asyncio.wait_for(run_code(), timeout=timeout)
            except asyncio.TimeoutError:
                return {"error": f"Execution timed out after {timeout}s", "stdout": stdout_capture.getvalue()}
            
            stdout = stdout_capture.getvalue()
            stderr = stderr_capture.getvalue()
            
            # Get return value if last expression
            result = None
            try:
                # Try to evaluate last expression
                last_line = code.strip().split("\n")[-1]
                if last_line and not last_line.startswith((" ", "\t", "#", "if", "for", "while", "def", "class", "with", "try")):
                    result = eval(last_line, globals_dict)
            except:
                pass
            
            return {
                "success": True,
                "stdout": stdout,
                "stderr": stderr,
                "result": result
            }
            
        except Exception as e:
            return {
                "error": f"{type(e).__name__}: {str(e)}",
                "traceback": traceback.format_exc(),
                "stdout": stdout_capture.getvalue()
            }
        finally:
            sys.stdout = old_stdout
            sys.stderr = old_stderr
    
    @BasePlugin.provides("code.execute_file", "Execute a Python file")
    async def execute_file(self, filepath: str, timeout: int = None, args: List[str] = None) -> Dict:
        """Execute a Python file as subprocess."""
        timeout = timeout or self.timeout
        p = Path(filepath).expanduser().resolve()
        
        if not p.exists():
            return {"error": "File not found"}
        
        try:
            cmd = [sys.executable, str(p)]
            if args:
                cmd.extend(args)
            
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=str(p.parent)
            )
            
            try:
                stdout, stderr = await asyncio.wait_for(
                    proc.communicate(), timeout=timeout
                )
                return {
                    "success": proc.returncode == 0,
                    "returncode": proc.returncode,
                    "stdout": stdout.decode(),
                    "stderr": stderr.decode()
                }
            except asyncio.TimeoutError:
                proc.kill()
                await proc.wait()
                return {"error": f"Execution timed out after {timeout}s"}
                
        except Exception as e:
            return {"error": str(e)}
    
    @BasePlugin.provides("code.install_package", "Install Python package")
    async def install_package(self, package: str) -> Dict:
        """Install a package via pip."""
        try:
            result = subprocess.run(
                [sys.executable, "-m", "pip", "install", package],
                capture_output=True, text=True, timeout=120
            )
            return {
                "success": result.returncode == 0,
                "output": result.stdout,
                "error": result.stderr if result.returncode != 0 else None
            }
        except Exception as e:
            return {"error": str(e)}
    
    @BasePlugin.provides("code.list_packages", "List installed packages")
    async def list_packages(self) -> List[Dict]:
        """List installed packages."""
        try:
            result = subprocess.run(
                [sys.executable, "-m", "pip", "list", "--format=json"],
                capture_output=True, text=True
            )
            if result.returncode == 0:
                return json.loads(result.stdout)
        except:
            pass
        return []
    
    @BasePlugin.provides("code.get_output", "Get last execution output")
    async def get_output(self) -> Dict:
        """This would return cached output - implement if needed."""
        return {"note": "Output caching not implemented"}