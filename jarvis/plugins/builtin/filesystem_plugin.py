"""Filesystem plugin - file operations, search, watch."""
from __future__ import annotations
import asyncio
import logging
import os
import shutil
import mimetypes
from pathlib import Path
from typing import Any, Dict, List, Optional
from datetime import datetime
import fnmatch

from core.plugin import BasePlugin, PluginManifest
from core.config import get_settings

logger = logging.getLogger(__name__)


class FilesystemPlugin(BasePlugin):
    """File system operations."""
    
    def _create_manifest(self) -> PluginManifest:
        return PluginManifest(
            name="filesystem",
            version="1.0.0",
            description="File system operations and search",
            author="JARVIS",
            provides=[
                "fs.read_file", "fs.write_file", "fs.list_directory", "fs.search_files",
                "fs.copy_file", "fs.move_file", "fs.delete_file", "fs.create_directory",
                "fs.get_file_info", "fs.watch_directory"
            ],
            config_schema={
                "allowed_paths": {"type": "array", "items": {"type": "string"}, "default": ["~"]},
                "max_file_size_mb": {"type": "integer", "default": 100}
            },
            tags=["system", "files"]
        )
    
    async def initialize(self) -> bool:
        self.config = get_settings().filesystem if hasattr(get_settings(), 'filesystem') else None
        self.allowed_paths = self.config.get_config("allowed_paths") if self.config else [str(Path.home())]
        self.allowed_paths = [Path(p).expanduser().resolve() for p in self.allowed_paths]
        self.max_size = (self.config.get_config("max_file_size_mb") if self.config else 100) * 1024 * 1024
        self._watchers: Dict[str, asyncio.Task] = {}
        logger.info(f"Filesystem plugin initialized. Allowed: {self.allowed_paths}")
        return True
    
    async def shutdown(self):
        for task in self._watchers.values():
            task.cancel()
    
    def _resolve_path(self, path: str) -> Path:
        """Resolve and validate path."""
        p = Path(path).expanduser().resolve()
        
        # Check if path is within allowed directories
        allowed = False
        for allowed_path in self.allowed_paths:
            try:
                p.relative_to(allowed_path)
                allowed = True
                break
            except ValueError:
                continue
        
        if not allowed:
            raise PermissionError(f"Path not allowed: {path}")
        
        return p
    
    @BasePlugin.provides("fs.read_file", "Read file contents")
    async def read_file(self, path: str, encoding: str = "utf-8") -> Dict:
        """Read file."""
        p = self._resolve_path(path)
        
        if not p.exists():
            return {"error": "File not found"}
        
        if p.stat().st_size > self.max_size:
            return {"error": "File too large"}
        
        try:
            if p.suffix in [".jpg", ".jpeg", ".png", ".gif", ".pdf", ".exe", ".dll", ".bin"]:
                return {"error": "Binary file - use appropriate viewer"}
            
            content = p.read_text(encoding=encoding)
            return {
                "path": str(p),
                "content": content,
                "size": p.stat().st_size,
                "modified": datetime.fromtimestamp(p.stat().st_mtime).isoformat()
            }
        except UnicodeDecodeError:
            return {"error": "Binary file or encoding issue"}
        except Exception as e:
            return {"error": str(e)}
    
    @BasePlugin.provides("fs.write_file", "Write file contents")
    async def write_file(self, path: str, content: str, encoding: str = "utf-8", create_dirs: bool = True) -> Dict:
        """Write file."""
        p = self._resolve_path(path)
        
        try:
            if create_dirs:
                p.parent.mkdir(parents=True, exist_ok=True)
            
            p.write_text(content, encoding=encoding)
            return {
                "success": True,
                "path": str(p),
                "size": p.stat().st_size
            }
        except Exception as e:
            return {"error": str(e)}
    
    @BasePlugin.provides("fs.list_directory", "List directory contents")
    async def list_directory(self, path: str = "~", show_hidden: bool = False) -> List[Dict]:
        """List directory."""
        p = self._resolve_path(path)
        
        if not p.exists() or not p.is_dir():
            return [{"error": "Directory not found"}]
        
        items = []
        for item in p.iterdir():
            if not show_hidden and item.name.startswith("."):
                continue
            
            stat = item.stat()
            items.append({
                "name": item.name,
                "path": str(item),
                "type": "directory" if item.is_dir() else "file",
                "size": stat.st_size if item.is_file() else None,
                "modified": datetime.fromtimestamp(stat.st_mtime).isoformat(),
                "mime_type": mimetypes.guess_type(str(item))[0] if item.is_file() else None
            })
        
        # Sort: directories first, then by name
        items.sort(key=lambda x: (x["type"] == "file", x["name"].lower()))
        return items
    
    @BasePlugin.provides("fs.search_files", "Search files by pattern")
    async def search_files(
        self,
        pattern: str,
        path: str = "~",
        recursive: bool = True,
        file_type: str = None,
        max_results: int = 100
    ) -> List[Dict]:
        """Search files."""
        p = self._resolve_path(path)
        results = []
        
        if recursive:
            iterator = p.rglob("*")
        else:
            iterator = p.glob("*")
        
        for item in iterator:
            if len(results) >= max_results:
                break
            
            if file_type and item.is_file():
                mime = mimetypes.guess_type(str(item))[0]
                if not mime or not mime.startswith(file_type):
                    continue
            
            if fnmatch.fnmatch(item.name, pattern) or fnmatch.fnmatch(str(item), pattern):
                stat = item.stat()
                results.append({
                    "name": item.name,
                    "path": str(item),
                    "type": "directory" if item.is_dir() else "file",
                    "size": stat.st_size if item.is_file() else None,
                    "modified": datetime.fromtimestamp(stat.st_mtime).isoformat()
                })
        
        return results
    
    @BasePlugin.provides("fs.copy_file", "Copy file or directory")
    async def copy_file(self, source: str, destination: str) -> Dict:
        """Copy file/directory."""
        src = self._resolve_path(source)
        dst = self._resolve_path(destination)
        
        try:
            if src.is_dir():
                shutil.copytree(src, dst, dirs_exist_ok=True)
            else:
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
            return {"success": True, "destination": str(dst)}
        except Exception as e:
            return {"error": str(e)}
    
    @BasePlugin.provides("fs.move_file", "Move/rename file or directory")
    async def move_file(self, source: str, destination: str) -> Dict:
        """Move file/directory."""
        src = self._resolve_path(source)
        dst = self._resolve_path(destination)
        
        try:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(src), str(dst))
            return {"success": True, "destination": str(dst)}
        except Exception as e:
            return {"error": str(e)}
    
    @BasePlugin.provides("fs.delete_file", "Delete file or directory")
    async def delete_file(self, path: str, recursive: bool = False) -> Dict:
        """Delete file/directory."""
        p = self._resolve_path(path)
        
        try:
            if p.is_dir():
                if recursive:
                    shutil.rmtree(p)
                else:
                    p.rmdir()  # Only empty dirs
            else:
                p.unlink()
            return {"success": True}
        except Exception as e:
            return {"error": str(e)}
    
    @BasePlugin.provides("fs.create_directory", "Create directory")
    async def create_directory(self, path: str, parents: bool = True) -> Dict:
        """Create directory."""
        p = self._resolve_path(path)
        
        try:
            p.mkdir(parents=parents, exist_ok=True)
            return {"success": True, "path": str(p)}
        except Exception as e:
            return {"error": str(e)}
    
    @BasePlugin.provides("fs.get_file_info", "Get file metadata")
    async def get_file_info(self, path: str) -> Dict:
        """Get file info."""
        p = self._resolve_path(path)
        
        if not p.exists():
            return {"error": "Not found"}
        
        stat = p.stat()
        return {
            "path": str(p),
            "name": p.name,
            "type": "directory" if p.is_dir() else "file",
            "size": stat.st_size,
            "created": datetime.fromtimestamp(stat.st_ctime).isoformat(),
            "modified": datetime.fromtimestamp(stat.st_mtime).isoformat(),
            "accessed": datetime.fromtimestamp(stat.st_atime).isoformat(),
            "mime_type": mimetypes.guess_type(str(p))[0] if p.is_file() else None,
            "permissions": oct(stat.st_mode)[-3:],
            "is_symlink": p.is_symlink()
        }
    
    @BasePlugin.provides("fs.watch_directory", "Watch directory for changes")
    async def watch_directory(self, path: str, callback_event: str = "fs.file_changed") -> Dict:
        """Watch directory (returns immediately, emits events on changes)."""
        p = self._resolve_path(path)
        
        if str(p) in self._watchers:
            return {"error": "Already watching"}
        
        if not p.exists() or not p.is_dir():
            return {"error": "Directory not found"}
        
        try:
            from watchdog.observers import Observer
            from watchdog.events import FileSystemEventHandler
            
            class Handler(FileSystemEventHandler):
                def __init__(self, plugin, event_type):
                    self.plugin = plugin
                    self.event_type = event_type
                
                def on_any_event(self, event):
                    if event.is_directory:
                        return
                    asyncio.create_task(self.plugin.event_bus.emit(
                        self.event_type,
                        {
                            "path": event.src_path,
                            "event_type": event.event_type,
                            "is_directory": event.is_directory
                        },
                        source="filesystem"
                    ))
            
            observer = Observer()
            observer.schedule(Handler(self, callback_event), str(p), recursive=True)
            observer.start()
            
            self._watchers[str(p)] = observer
            return {"success": True, "watching": str(p)}
        except ImportError:
            return {"error": "watchdog not installed. Run: pip install watchdog"}
        except Exception as e:
            return {"error": str(e)}