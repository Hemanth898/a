"""Screen vision plugin - capture and analyze screen content."""
from __future__ import annotations
import asyncio
import logging
import base64
import io
import platform
import subprocess
import hashlib
from typing import Any, Dict, List, Optional
from pathlib import Path
from datetime import datetime

from core.plugin import BasePlugin, PluginManifest
from core.config import get_settings
from core.events import get_event_bus

logger = logging.getLogger(__name__)


class ScreenVisionPlugin(BasePlugin):
    """Screen capture and analysis."""
    
    def _create_manifest(self) -> PluginManifest:
        return PluginManifest(
            name="screen_vision",
            version="1.0.0",
            description="Capture and analyze screen content",
            author="JARVIS",
            provides=[
                "vision.capture_screen", "vision.capture_region", "vision.get_active_window",
                "vision.list_windows", "vision.analyze_screen", "vision.find_text",
                "vision.find_image", "vision.start_monitoring", "vision.stop_monitoring"
            ],
            config_schema={
                "enabled": {"type": "boolean", "default": True},
                "interval_seconds": {"type": "integer", "default": 2},
                "save_dir": {"type": "string", "default": "data/screenshots"}
            },
            tags=["vision", "screen", "analysis"]
        )
    
    async def initialize(self) -> bool:
        vision_config = get_settings().vision if hasattr(get_settings(), 'vision') else None
        self.enabled = vision_config.screen_capture.enabled if vision_config else True
        self.interval = vision_config.screen_capture.interval_seconds if vision_config else 2
        self.save_dir = Path("data/screenshots").expanduser()
        self.save_dir.mkdir(parents=True, exist_ok=True)
        
        self._monitor_task: Optional[asyncio.Task] = None
        self._last_capture: Optional[bytes] = None
        self._last_analysis: Optional[Dict] = None
        self.event_bus = get_event_bus()
        
        logger.info(f"Screen vision initialized: {self.save_dir}")
        return True
    
    async def shutdown(self):
        await self.stop_monitoring()
    
    @BasePlugin.provides("vision.capture_screen", "Capture full screen")
    async def capture_screen(self, save: bool = False) -> Dict:
        """Capture full screen."""
        try:
            import mss
            with mss.mss() as sct:
                monitor = sct.monitors[1]  # Primary monitor
                screenshot = sct.grab(monitor)
                
                # Convert to PNG bytes
                from PIL import Image
                img = Image.frombytes("RGB", screenshot.size, screenshot.rgb)
                
                buffer = io.BytesIO()
                img.save(buffer, format="PNG")
                png_bytes = buffer.getvalue()
                
                self._last_capture = png_bytes
                
                result = {
                    "width": screenshot.width,
                    "height": screenshot.height,
                    "timestamp": datetime.now().isoformat(),
                    "base64": base64.b64encode(png_bytes).decode()
                }
                
                if save:
                    filename = self.save_dir / f"screen_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
                    with open(filename, "wb") as f:
                        f.write(png_bytes)
                    result["saved_path"] = str(filename)
                
                return result
        except ImportError:
            return {"error": "mss and Pillow required. Run: pip install mss pillow"}
        except Exception as e:
            return {"error": str(e)}
    
    @BasePlugin.provides("vision.capture_region", "Capture screen region")
    async def capture_region(self, x: int, y: int, width: int, height: int, save: bool = False) -> Dict:
        """Capture specific region."""
        try:
            import mss
            with mss.mss() as sct:
                region = {"left": x, "top": y, "width": width, "height": height}
                screenshot = sct.grab(region)
                
                from PIL import Image
                img = Image.frombytes("RGB", screenshot.size, screenshot.rgb)
                
                buffer = io.BytesIO()
                img.save(buffer, format="PNG")
                png_bytes = buffer.getvalue()
                
                result = {
                    "x": x, "y": y, "width": width, "height": height,
                    "timestamp": datetime.now().isoformat(),
                    "base64": base64.b64encode(png_bytes).decode()
                }
                
                if save:
                    filename = self.save_dir / f"region_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
                    with open(filename, "wb") as f:
                        f.write(png_bytes)
                    result["saved_path"] = str(filename)
                
                return result
        except Exception as e:
            return {"error": str(e)}
    
    @BasePlugin.provides("vision.get_active_window", "Get active window info")
    async def get_active_window(self) -> Dict:
        """Get active window."""
        try:
            if platform.system().lower() == "windows":
                import win32gui
                hwnd = win32gui.GetForegroundWindow()
                title = win32gui.GetWindowText(hwnd)
                rect = win32gui.GetWindowRect(hwnd)
                return {
                    "handle": hwnd,
                    "title": title,
                    "x": rect[0], "y": rect[1],
                    "width": rect[2] - rect[0],
                    "height": rect[3] - rect[1]
                }
            elif platform.system().lower() == "darwin":
                script = '''
                tell application "System Events"
                    set frontApp to name of first application process whose frontmost is true
                end tell
                tell application frontApp
                    set win to first window
                    return {name:frontApp, title:name of win, bounds:position of win & size of win}
                end tell
                '''
                result = subprocess.run(["osascript", "-e", script], capture_output=True, text=True)
                if result.stdout:
                    return {"raw": result.stdout.strip()}
            else:
                # Linux - use xdotool
                result = subprocess.run(["xdotool", "getactivewindow", "getwindowname"],
                                      capture_output=True, text=True)
                if result.stdout:
                    return {"title": result.stdout.strip()}
        except Exception as e:
            return {"error": str(e)}
        return {"error": "Not available on this platform"}
    
    @BasePlugin.provides("vision.list_windows", "List all windows")
    async def list_windows(self) -> List[Dict]:
        """List all visible windows."""
        windows = []
        try:
            if platform.system().lower() == "windows":
                import win32gui
                def enum_windows(hwnd, _):
                    if win32gui.IsWindowVisible(hwnd):
                        title = win32gui.GetWindowText(hwnd)
                        if title:
                            rect = win32gui.GetWindowRect(hwnd)
                            windows.append({
                                "handle": hwnd,
                                "title": title,
                                "x": rect[0], "y": rect[1],
                                "width": rect[2] - rect[0],
                                "height": rect[3] - rect[1]
                            })
                win32gui.EnumWindows(enum_windows, None)
        except Exception as e:
            return [{"error": str(e)}]
        return windows
    
    @BasePlugin.provides("vision.analyze_screen", "Analyze screen with LLM (requires vision model)")
    async def analyze_screen(self, prompt: str = "What's on the screen?", use_last: bool = True) -> Dict:
        """Analyze screen content - requires multimodal LLM."""
        # This would integrate with a vision-capable LLM (GPT-4V, LLaVA, etc.)
        # For now, return basic info
        if use_last and self._last_capture:
            return {
                "note": "Full LLM vision analysis requires integration with vision model",
                "has_capture": True,
                "size": len(self._last_capture),
                "prompt": prompt
            }
        
        capture = await self.capture_screen()
        if "error" in capture:
            return capture
        
        return {
            "note": "Vision analysis requires multimodal LLM (GPT-4V, LLaVA, etc.)",
            "capture_info": {
                "width": capture.get("width"),
                "height": capture.get("height"),
                "timestamp": capture.get("timestamp")
            },
            "prompt": prompt
        }
    
    @BasePlugin.provides("vision.find_text", "Find text on screen (OCR)")
    async def find_text(self, text: str, region: Dict = None) -> Dict:
        """Find text on screen using OCR."""
        try:
            import pytesseract
            from PIL import Image
            
            if region:
                capture = await self.capture_region(region["x"], region["y"], region["width"], region["height"])
            else:
                capture = await self.capture_screen()
            
            if "error" in capture:
                return capture
            
            img = Image.open(io.BytesIO(base64.b64decode(capture["base64"])))
            ocr_data = pytesseract.image_to_data(img, output_type=pytesseract.Output.DICT)
            
            matches = []
            for i, word in enumerate(ocr_data["text"]):
                if text.lower() in word.lower() and word.strip():
                    matches.append({
                        "text": word,
                        "confidence": ocr_data["conf"][i],
                        "x": ocr_data["left"][i],
                        "y": ocr_data["top"][i],
                        "width": ocr_data["width"][i],
                        "height": ocr_data["height"][i]
                    })
            
            return {"matches": matches, "count": len(matches)}
        except ImportError:
            return {"error": "pytesseract required. Run: pip install pytesseract"}
        except Exception as e:
            return {"error": str(e)}
    
    @BasePlugin.provides("vision.find_image", "Find image on screen (template matching)")
    async def find_image(self, template_path: str, threshold: float = 0.8) -> Dict:
        """Find template image on screen."""
        try:
            import cv2
            import numpy as np
            
            # Load template
            template = cv2.imread(template_path, cv2.IMREAD_COLOR)
            if template is None:
                return {"error": "Template not found"}
            
            # Capture screen
            capture = await self.capture_screen()
            if "error" in capture:
                return capture
            
            # Convert to OpenCV format
            screen_img = Image.open(io.BytesIO(base64.b64decode(capture["base64"])))
            screen_cv = cv2.cvtColor(np.array(screen_img), cv2.COLOR_RGB2BGR)
            
            # Template matching
            result = cv2.matchTemplate(screen_cv, template, cv2.TM_CCOEFF_NORMED)
            locations = np.where(result >= threshold)
            
            matches = []
            for pt in zip(*locations[::-1]):
                matches.append({
                    "x": int(pt[0]),
                    "y": int(pt[1]),
                    "width": template.shape[1],
                    "height": template.shape[0],
                    "confidence": float(result[pt[1], pt[0]])
                })
            
            return {"matches": matches, "count": len(matches)}
        except ImportError:
            return {"error": "opencv-python required. Run: pip install opencv-python"}
        except Exception as e:
            return {"error": str(e)}
    
    @BasePlugin.provides("vision.start_monitoring", "Start periodic screen monitoring")
    async def start_monitoring(self, interval: int = None, callback_event: str = "vision.screen_changed") -> Dict:
        """Start monitoring screen for changes."""
        if self._monitor_task:
            return {"error": "Already monitoring"}
        
        interval = interval or self.interval
        self._monitor_task = asyncio.create_task(self._monitor_loop(interval, callback_event))
        return {"success": True, "interval": interval}
    
    @BasePlugin.provides("vision.stop_monitoring", "Stop screen monitoring")
    async def stop_monitoring(self) -> Dict:
        """Stop monitoring."""
        if self._monitor_task:
            self._monitor_task.cancel()
            try:
                await self._monitor_task
            except asyncio.CancelledError:
                pass
            self._monitor_task = None
            return {"success": True}
        return {"error": "Not monitoring"}
    
    async def _monitor_loop(self, interval: int, callback_event: str):
        """Monitor loop - detect screen changes."""
        import mss
        from PIL import Image
        
        last_hash = None
        
        with mss.mss() as sct:
            while True:
                await asyncio.sleep(interval)
                
                try:
                    screenshot = sct.grab(sct.monitors[1])
                    img = Image.frombytes("RGB", screenshot.size, screenshot.rgb)
                    
                    # Simple hash comparison
                    import hashlib
                    current_hash = hashlib.md5(img.tobytes()).hexdigest()
                    
                    if last_hash and current_hash != last_hash:
                        # Screen changed
                        buffer = io.BytesIO()
                        img.save(buffer, format="PNG")
                        png_bytes = buffer.getvalue()
                        
                        await self.event_bus.emit(callback_event, {
                            "timestamp": datetime.now().isoformat(),
                            "base64": base64.b64encode(png_bytes).decode(),
                            "width": screenshot.width,
                            "height": screenshot.height
                        }, source="screen_vision")
                    
                    last_hash = current_hash
                except Exception as e:
                    logger.error(f"Monitor error: {e}")