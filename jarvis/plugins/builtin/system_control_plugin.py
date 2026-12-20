"""System control plugin - apps, media, volume, power."""
from __future__ import annotations
import asyncio
import logging
import platform
import subprocess
import psutil
from typing import Any, Dict, List, Optional

from core.plugin import BasePlugin, PluginManifest

logger = logging.getLogger(__name__)


class SystemControlPlugin(BasePlugin):
    """System control - apps, media, volume, power, monitoring."""
    
    def _create_manifest(self) -> PluginManifest:
        return PluginManifest(
            name="system_control",
            version="1.0.0",
            description="Control system: apps, media, volume, power, monitoring",
            author="JARVIS",
            provides=[
                "sys.launch_app", "sys.close_app", "sys.list_apps", "sys.get_running_apps",
                "sys.volume_get", "sys.volume_set", "sys.volume_mute",
                "sys.media_play_pause", "sys.media_next", "sys.media_previous",
                "sys.media_get_info",
                "sys.sleep", "sys.shutdown", "sys.restart", "sys.lock",
                "sys.get_stats", "sys.get_processes", "sys.kill_process"
            ],
            tags=["system", "control"]
        )
    
    async def initialize(self) -> bool:
        self.system = platform.system().lower()
        logger.info(f"System control initialized: {self.system}")
        return True
    
    async def shutdown(self):
        pass
    
    # App control
    @BasePlugin.provides("sys.launch_app", "Launch an application")
    async def launch_app(self, app_name: str, args: List[str] = None) -> Dict:
        """Launch an application."""
        try:
            if self.system == "windows":
                # Try start command
                cmd = ["start", "", app_name]
                if args:
                    cmd.extend(args)
                subprocess.Popen(cmd, shell=True)
            elif self.system == "darwin":
                cmd = ["open", "-a", app_name]
                if args:
                    cmd.extend(["--args"] + args)
                subprocess.Popen(cmd)
            else:  # Linux
                cmd = [app_name]
                if args:
                    cmd.extend(args)
                subprocess.Popen(cmd)
            
            return {"success": True, "app": app_name}
        except Exception as e:
            return {"error": str(e)}
    
    @BasePlugin.provides("sys.close_app", "Close an application")
    async def close_app(self, app_name: str, force: bool = False) -> Dict:
        """Close an application."""
        try:
            killed = []
            for proc in psutil.process_iter(['name', 'pid']):
                if app_name.lower() in proc.info['name'].lower():
                    if force:
                        proc.kill()
                    else:
                        proc.terminate()
                    killed.append({"name": proc.info['name'], "pid": proc.info['pid']})
            
            if killed:
                await asyncio.sleep(0.5)
                return {"success": True, "killed": killed}
            return {"error": "App not found"}
        except Exception as e:
            return {"error": str(e)}
    
    @BasePlugin.provides("sys.list_apps", "List installed applications")
    async def list_apps(self) -> List[Dict]:
        """List installed applications."""
        apps = []
        
        if self.system == "windows":
            # Check common install locations
            import winreg
            paths = [
                r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall",
                r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"
            ]
            for path in paths:
                try:
                    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path) as key:
                        for i in range(winreg.QueryInfoKey(key)[0]):
                            subkey_name = winreg.EnumKey(key, i)
                            with winreg.OpenKey(key, subkey_name) as subkey:
                                try:
                                    name = winreg.QueryValueEx(subkey, "DisplayName")[0]
                                    install_loc = winreg.QueryValueEx(subkey, "InstallLocation")[0] if winreg.QueryValueEx(subkey, "InstallLocation") else ""
                                    apps.append({"name": name, "path": install_loc})
                                except:
                                    pass
                except:
                    pass
        elif self.system == "darwin":
            # Check /Applications
            app_dir = Path("/Applications")
            if app_dir.exists():
                for app in app_dir.glob("*.app"):
                    apps.append({"name": app.stem, "path": str(app)})
        else:
            # Linux - check .desktop files
            desktop_dirs = [
                Path("/usr/share/applications"),
                Path.home() / ".local/share/applications"
            ]
            for d in desktop_dirs:
                if d.exists():
                    for desktop in d.glob("*.desktop"):
                        try:
                            content = desktop.read_text()
                            name = ""
                            exec_cmd = ""
                            for line in content.split("\n"):
                                if line.startswith("Name="):
                                    name = line[5:]
                                elif line.startswith("Exec="):
                                    exec_cmd = line[5:].split("%")[0]
                            if name:
                                apps.append({"name": name, "command": exec_cmd})
                        except:
                            pass
        
        return apps
    
    @BasePlugin.provides("sys.get_running_apps", "Get running applications")
    async def get_running_apps(self) -> List[Dict]:
        """Get running applications with windows."""
        apps = []
        for proc in psutil.process_iter(['pid', 'name', 'cpu_percent', 'memory_percent', 'create_time']):
            try:
                info = proc.info
                if info['name'] and info['cpu_percent'] > 0:
                    apps.append({
                        "pid": info['pid'],
                        "name": info['name'],
                        "cpu_percent": info['cpu_percent'],
                        "memory_percent": round(info['memory_percent'], 1),
                        "running_since": info['create_time']
                    })
            except:
                pass
        return sorted(apps, key=lambda x: x['cpu_percent'], reverse=True)[:20]
    
    # Volume control
    @BasePlugin.provides("sys.volume_get", "Get system volume")
    async def volume_get(self) -> Dict:
        """Get current volume."""
        try:
            if self.system == "windows":
                from ctypes import cast, POINTER
                from comtypes import CLSCTX_ALL
                from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
                
                devices = AudioUtilities.GetSpeakers()
                interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
                volume = cast(interface, POINTER(IAudioEndpointVolume))
                
                level = volume.GetMasterVolumeLevelScalar()
                muted = volume.GetMute()
                return {"volume": round(level * 100), "muted": bool(muted)}
            elif self.system == "darwin":
                result = subprocess.run(["osascript", "-e", "output volume of (get volume settings)"], 
                                      capture_output=True, text=True)
                vol = int(result.stdout.strip()) if result.stdout.strip() else 0
                result = subprocess.run(["osascript", "-e", "output muted of (get volume settings)"],
                                      capture_output=True, text=True)
                muted = result.stdout.strip() == "true"
                return {"volume": vol, "muted": muted}
            else:
                # Linux - use pactl
                result = subprocess.run(["pactl", "get-sink-volume", "@DEFAULT_SINK@"],
                                      capture_output=True, text=True)
                if result.stdout:
                    import re
                    match = re.search(r'(\d+)%', result.stdout)
                    vol = int(match.group(1)) if match else 0
                    
                    result = subprocess.run(["pactl", "get-sink-mute", "@DEFAULT_SINK@"],
                                          capture_output=True, text=True)
                    muted = "yes" in result.stdout.lower()
                    return {"volume": vol, "muted": muted}
        except Exception as e:
            return {"error": str(e)}
        return {"error": "Volume control not available"}
    
    @BasePlugin.provides("sys.volume_set", "Set system volume")
    async def volume_set(self, level: int) -> Dict:
        """Set volume (0-100)."""
        level = max(0, min(100, level))
        
        try:
            if self.system == "windows":
                from ctypes import cast, POINTER
                from comtypes import CLSCTX_ALL
                from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
                
                devices = AudioUtilities.GetSpeakers()
                interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
                volume = cast(interface, POINTER(IAudioEndpointVolume))
                volume.SetMasterVolumeLevelScalar(level / 100.0, None)
            elif self.system == "darwin":
                subprocess.run(["osascript", "-e", f"set volume output volume {level}"])
            else:
                subprocess.run(["pactl", "set-sink-volume", "@DEFAULT_SINK@", f"{level}%"])
            
            return {"success": True, "volume": level}
        except Exception as e:
            return {"error": str(e)}
    
    @BasePlugin.provides("sys.volume_mute", "Mute/unmute system volume")
    async def volume_mute(self, mute: bool = True) -> Dict:
        """Mute or unmute."""
        try:
            if self.system == "windows":
                from ctypes import cast, POINTER
                from comtypes import CLSCTX_ALL
                from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
                
                devices = AudioUtilities.GetSpeakers()
                interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
                volume = cast(interface, POINTER(IAudioEndpointVolume))
                volume.SetMute(1 if mute else 0, None)
            elif self.system == "darwin":
                subprocess.run(["osascript", "-e", f"set volume output muted {str(mute).lower()}"])
            else:
                subprocess.run(["pactl", "set-sink-mute", "@DEFAULT_SINK@", "1" if mute else "0"])
            
            return {"success": True, "muted": mute}
        except Exception as e:
            return {"error": str(e)}
    
    # Media control
    @BasePlugin.provides("sys.media_play_pause", "Play/pause media")
    async def media_play_pause(self) -> Dict:
        """Toggle play/pause."""
        return await self._send_media_key("play_pause")
    
    @BasePlugin.provides("sys.media_next", "Next track")
    async def media_next(self) -> Dict:
        """Next track."""
        return await self._send_media_key("next_track")
    
    @BasePlugin.provides("sys.media_previous", "Previous track")
    async def media_previous(self) -> Dict:
        """Previous track."""
        return await self._send_media_key("previous_track")
    
    async def _send_media_key(self, key: str) -> Dict:
        """Send media key."""
        try:
            if self.system == "windows":
                import ctypes
                # Virtual key codes
                vk_codes = {
                    "play_pause": 0xB3,
                    "next_track": 0xB0,
                    "previous_track": 0xB1
                }
                vk = vk_codes.get(key)
                if vk:
                    ctypes.windll.user32.keybd_event(vk, 0, 0, 0)
                    ctypes.windll.user32.keybd_event(vk, 0, 2, 0)
            elif self.system == "darwin":
                key_map = {
                    "play_pause": "playpause",
                    "next_track": "next",
                    "previous_track": "previous"
                }
                subprocess.run(["osascript", "-e", f'tell application "System Events" to key code {key_map[key]}'])
            else:
                # Linux - use playerctl
                cmd_map = {
                    "play_pause": "play-pause",
                    "next_track": "next",
                    "previous_track": "previous"
                }
                subprocess.run(["playerctl", cmd_map[key]])
            
            return {"success": True}
        except Exception as e:
            return {"error": str(e)}
    
    @BasePlugin.provides("sys.media_get_info", "Get current media info")
    async def media_get_info(self) -> Dict:
        """Get current media info."""
        try:
            if self.system == "darwin":
                script = '''
                tell application "System Events"
                    set appName to name of first process whose background only is false
                end tell
                tell application appName
                    if player state is playing then
                        return {name:name, artist:artist, album:album, state:player state}
                    end if
                end tell
                '''
                result = subprocess.run(["osascript", "-e", script], capture_output=True, text=True)
                if result.stdout:
                    return {"playing": True, "info": result.stdout.strip()}
            elif self.system == "linux":
                result = subprocess.run(["playerctl", "metadata", "--format", "{{title}}|{{artist}}|{{album}}|{{status}}"],
                                      capture_output=True, text=True)
                if result.stdout.strip():
                    parts = result.stdout.strip().split("|")
                    return {
                        "playing": parts[3] == "Playing",
                        "title": parts[0],
                        "artist": parts[1],
                        "album": parts[2]
                    }
        except Exception as e:
            pass
        return {"playing": False}
    
    # Power management
    @BasePlugin.provides("sys.sleep", "Put system to sleep")
    async def sleep(self) -> Dict:
        """Sleep."""
        try:
            if self.system == "windows":
                subprocess.run(["rundll32.exe", "powrprof.dll,SetSuspendState", "0", "1", "0"])
            elif self.system == "darwin":
                subprocess.run(["pmset", "sleepnow"])
            else:
                subprocess.run(["systemctl", "suspend"])
            return {"success": True}
        except Exception as e:
            return {"error": str(e)}
    
    @BasePlugin.provides("sys.shutdown", "Shutdown system")
    async def shutdown(self, delay: int = 0) -> Dict:
        """Shutdown."""
        try:
            if self.system == "windows":
                subprocess.run(["shutdown", "/s", f"/t", str(delay)])
            else:
                subprocess.run(["shutdown", "-h", f"+{delay//60}" if delay else "now"])
            return {"success": True}
        except Exception as e:
            return {"error": str(e)}
    
    @BasePlugin.provides("sys.restart", "Restart system")
    async def restart(self, delay: int = 0) -> Dict:
        """Restart."""
        try:
            if self.system == "windows":
                subprocess.run(["shutdown", "/r", f"/t", str(delay)])
            else:
                subprocess.run(["shutdown", "-r", f"+{delay//60}" if delay else "now"])
            return {"success": True}
        except Exception as e:
            return {"error": str(e)}
    
    @BasePlugin.provides("sys.lock", "Lock screen")
    async def lock(self) -> Dict:
        """Lock screen."""
        try:
            if self.system == "windows":
                import ctypes
                ctypes.windll.user32.LockWorkStation()
            elif self.system == "darwin":
                subprocess.run(["pmset", "displaysleepnow"])
            else:
                subprocess.run(["loginctl", "lock-session"])
            return {"success": True}
        except Exception as e:
            return {"error": str(e)}
    
    # System monitoring
    @BasePlugin.provides("sys.get_stats", "Get system stats")
    async def get_stats(self) -> Dict:
        """Get system statistics."""
        try:
            cpu = psutil.cpu_percent(interval=0.5)
            cpu_per_core = psutil.cpu_percent(interval=0.5, percpu=True)
            memory = psutil.virtual_memory()
            disk = psutil.disk_usage("/")
            net = psutil.net_io_counters()
            boot = psutil.boot_time()
            
            return {
                "cpu": {
                    "total_percent": cpu,
                    "per_core": cpu_per_core,
                    "count": psutil.cpu_count()
                },
                "memory": {
                    "total": memory.total,
                    "available": memory.available,
                    "used": memory.used,
                    "percent": memory.percent
                },
                "disk": {
                    "total": disk.total,
                    "used": disk.used,
                    "free": disk.free,
                    "percent": disk.percent
                },
                "network": {
                    "bytes_sent": net.bytes_sent,
                    "bytes_recv": net.bytes_recv
                },
                "boot_time": boot,
                "uptime": asyncio.get_event_loop().time() - boot
            }
        except Exception as e:
            return {"error": str(e)}
    
    @BasePlugin.provides("sys.get_processes", "Get top processes")
    async def get_processes(self, limit: int = 20, sort_by: str = "cpu") -> List[Dict]:
        """Get top processes."""
        processes = []
        for proc in psutil.process_iter(['pid', 'name', 'cpu_percent', 'memory_percent', 'username', 'status']):
            try:
                info = proc.info
                if info['name']:
                    processes.append(info)
            except:
                pass
        
        if sort_by == "cpu":
            processes.sort(key=lambda x: x['cpu_percent'] or 0, reverse=True)
        elif sort_by == "memory":
            processes.sort(key=lambda x: x['memory_percent'] or 0, reverse=True)
        
        return processes[:limit]
    
    @BasePlugin.provides("sys.kill_process", "Kill a process")
    async def kill_process(self, pid: int, force: bool = False) -> Dict:
        """Kill process by PID."""
        try:
            proc = psutil.Process(pid)
            if force:
                proc.kill()
            else:
                proc.terminate()
            await asyncio.sleep(0.2)
            return {"success": True, "pid": pid}
        except psutil.NoSuchProcess:
            return {"error": "Process not found"}
        except Exception as e:
            return {"error": str(e)}