"""Home Assistant plugin - control smart home devices."""
from __future__ import annotations
import asyncio
import aiohttp
import logging
from typing import Any, Dict, List, Optional

from core.plugin import BasePlugin, PluginManifest
from core.config import get_settings
from core.events import Event, EventPriority, emit

logger = logging.getLogger(__name__)


class HomeAssistantPlugin(BasePlugin):
    """Home Assistant integration for smart home control."""
    
    def _create_manifest(self) -> PluginManifest:
        return PluginManifest(
            name="home_assistant",
            version="1.0.0",
            description="Control Home Assistant entities and automations",
            author="JARVIS",
            provides=[
                "ha.get_state", "ha.set_state", "ha.call_service",
                "ha.list_entities", "ha.get_areas", "ha.trigger_automation"
            ],
            requires=[],
            config_schema={
                "url": {"type": "string", "description": "Home Assistant URL"},
                "token": {"type": "string", "description": "Long-lived access token"},
                "auto_discover": {"type": "boolean", "default": True}
            },
            tags=["home", "automation", "iot"]
        )
    
    async def initialize(self) -> bool:
        self.config = get_settings().home_assistant
        self.base_url = self.config.url.rstrip("/")
        self.token = self.config.token
        self.session: Optional[aiohttp.ClientSession] = None
        self._entity_cache: Dict[str, Any] = {}
        self._ws_task: Optional[asyncio.Task] = None
        
        if not self.base_url or not self.token:
            logger.warning("Home Assistant not configured (url/token missing)")
            return False
        
        self.session = aiohttp.ClientSession(
            headers={"Authorization": f"Bearer {self.token}"},
            timeout=aiohttp.ClientTimeout(total=10)
        )
        
        # Test connection
        try:
            async with self.session.get(f"{self.base_url}/api/") as resp:
                if resp.status == 200:
                    logger.info("Home Assistant connected")
                    return True
        except Exception as e:
            logger.error(f"Home Assistant connection failed: {e}")
            return False
        
        return False
    
    async def shutdown(self):
        if self._ws_task:
            self._ws_task.cancel()
        if self.session:
            await self.session.close()
    
    async def on_start(self):
        # Start WebSocket for real-time updates
        self._ws_task = asyncio.create_task(self._websocket_listener())
        
        # Cache entities
        await self._refresh_entities()
        
        # Register event handlers
        self.on_event("jarvis.proactive.check", self._proactive_check)
    
    async def _websocket_listener(self):
        """Listen for HA state changes via WebSocket."""
        try:
            async with self.session.ws_connect(f"{self.base_url}/api/websocket") as ws:
                # Authenticate
                auth_msg = await ws.receive_json()
                if auth_msg.get("type") == "auth_required":
                    await ws.send_json({"type": "auth", "access_token": self.token})
                    auth_result = await ws.receive_json()
                    if auth_result.get("type") != "auth_ok":
                        logger.error("HA WebSocket auth failed")
                        return
                
                # Subscribe to state changes
                await ws.send_json({
                    "id": 1,
                    "type": "subscribe_events",
                    "event_type": "state_changed"
                })
                
                async for msg in ws:
                    if msg.type == aiohttp.WSMsgType.TEXT:
                        data = msg.json()
                        if data.get("type") == "event":
                            await self._handle_state_change(data["event"]["data"])
        except Exception as e:
            logger.error(f"HA WebSocket error: {e}")
    
    async def _handle_state_change(self, data: Dict):
        """Handle entity state change from WebSocket."""
        entity_id = data.get("entity_id")
        new_state = data.get("new_state")
        old_state = data.get("old_state")
        
        if new_state:
            self._entity_cache[entity_id] = new_state
            await emit("ha.state_changed", {
                "entity_id": entity_id,
                "state": new_state["state"],
                "attributes": new_state.get("attributes", {}),
                "old_state": old_state["state"] if old_state else None
            }, source="home_assistant")
    
    async def _refresh_entities(self):
        """Refresh entity cache from REST API."""
        try:
            async with self.session.get(f"{self.base_url}/api/states") as resp:
                if resp.status == 200:
                    entities = await resp.json()
                    self._entity_cache = {e["entity_id"]: e for e in entities}
                    logger.debug(f"Cached {len(entities)} HA entities")
        except Exception as e:
            logger.error(f"Failed to refresh entities: {e}")
    
    # Capabilities
    @BasePlugin.provides("ha.get_state", "Get the current state of an entity")
    async def get_state(self, entity_id: str) -> Dict[str, Any]:
        """Get entity state."""
        if entity_id in self._entity_cache:
            return self._entity_cache[entity_id]
        
        try:
            async with self.session.get(f"{self.base_url}/api/states/{entity_id}") as resp:
                if resp.status == 200:
                    return await resp.json()
        except Exception as e:
            logger.error(f"Get state failed: {e}")
        return {"error": "Entity not found"}
    
    @BasePlugin.provides("ha.set_state", "Set an entity state (if supported)")
    async def set_state(self, entity_id: str, state: str, attributes: Dict = None) -> bool:
        """Set entity state via service call."""
        domain = entity_id.split(".")[0]
        service = "turn_on" if state == "on" else "turn_off"
        return await self.call_service(domain, service, {"entity_id": entity_id})
    
    @BasePlugin.provides("ha.call_service", "Call a Home Assistant service")
    async def call_service(self, domain: str, service: str, data: Dict = None) -> bool:
        """Call a HA service."""
        try:
            payload = data or {}
            async with self.session.post(
                f"{self.base_url}/api/services/{domain}/{service}",
                json=payload
            ) as resp:
                return resp.status == 200
        except Exception as e:
            logger.error(f"Service call failed: {e}")
            return False
    
    @BasePlugin.provides("ha.list_entities", "List all entities, optionally filtered")
    async def list_entities(self, domain: str = None, area: str = None) -> List[Dict]:
        """List entities with optional filters."""
        await self._refresh_entities()
        
        entities = list(self._entity_cache.values())
        
        if domain:
            entities = [e for e in entities if e["entity_id"].startswith(f"{domain}.")]
        
        if area:
            entities = [e for e in entities if e.get("attributes", {}).get("area_id") == area]
        
        return [{
            "entity_id": e["entity_id"],
            "state": e["state"],
            "name": e.get("attributes", {}).get("friendly_name", e["entity_id"]),
            "domain": e["entity_id"].split(".")[0],
            "device_class": e.get("attributes", {}).get("device_class"),
            "area": e.get("attributes", {}).get("area_id")
        } for e in entities]
    
    @BasePlugin.provides("ha.get_areas", "List all areas")
    async def get_areas(self) -> List[Dict]:
        """Get all areas."""
        try:
            async with self.session.get(f"{self.base_url}/api/config/area_registry") as resp:
                if resp.status == 200:
                    return await resp.json()
        except Exception as e:
            logger.error(f"Get areas failed: {e}")
        return []
    
    @BasePlugin.provides("ha.trigger_automation", "Trigger an automation")
    async def trigger_automation(self, automation_id: str) -> bool:
        """Trigger an automation."""
        return await self.call_service("automation", "trigger", {"entity_id": automation_id})
    
    # Proactive
    async def _proactive_check(self, event: Event):
        """Proactive checks - e.g., lights at sunset."""
        # This would check time, sun position, etc.
        pass
    
    # Natural language helpers
    async def handle_command(self, command: str) -> str:
        """Process natural language home command."""
        command = command.lower()
        
        # Light control
        if any(w in command for w in ["light", "lamp", "bulb"]):
            if "on" in command or "turn on" in command:
                return await self._control_lights(command, True)
            elif "off" in command or "turn off" in command:
                return await self._control_lights(command, False)
            elif "dim" in command or "brightness" in command:
                return await self._set_brightness(command)
        
        # Climate
        if any(w in command for w in ["temperature", "thermostat", "heat", "cool", "ac"]):
            return await self._control_climate(command)
        
        # Locks
        if "lock" in command or "unlock" in command:
            return await self._control_locks(command)
        
        # Scenes
        if "scene" in command or "mode" in command:
            return await self._activate_scene(command)
        
        return "I didn't understand that home command."
    
    async def _control_lights(self, command: str, turn_on: bool) -> str:
        """Control lights based on natural language."""
        # Extract room/area
        areas = await self.get_areas()
        target_area = None
        for area in areas:
            if area["name"].lower() in command:
                target_area = area["area_id"]
                break
        
        # Get lights in area
        entities = await self.list_entities(domain="light")
        if target_area:
            entities = [e for e in entities if e.get("area") == target_area]
        
        if not entities:
            return f"No lights found{' in ' + target_area if target_area else ''}"
        
        service = "turn_on" if turn_on else "turn_off"
        for entity in entities:
            await self.call_service("light", service, {"entity_id": entity["entity_id"]})
        
        action = "on" if turn_on else "off"
        location = f" in {target_area}" if target_area else ""
        return f"Turned {action} {len(entities)} light(s){location}"
    
    async def _set_brightness(self, command: str) -> str:
        """Set light brightness."""
        import re
        match = re.search(r'(\d+)%', command)
        brightness = int(match.group(1)) if match else 50
        brightness = max(0, min(100, brightness))
        
        entities = await self.list_entities(domain="light")
        for entity in entities[:5]:  # Limit to first 5
            await self.call_service("light", "turn_on", {
                "entity_id": entity["entity_id"],
                "brightness_pct": brightness
            })
        
        return f"Set brightness to {brightness}% for {len(entities)} light(s)"
    
    async def _control_climate(self, command: str) -> str:
        """Control thermostat."""
        entities = await self.list_entities(domain="climate")
        if not entities:
            return "No climate devices found"
        
        import re
        # Extract temperature
        temp_match = re.search(r'(\d+)\s*(?:degrees?|°|c|f)', command, re.IGNORECASE)
        
        for entity in entities:
            if "heat" in command or "warm" in command:
                await self.call_service("climate", "set_hvac_mode", {
                    "entity_id": entity["entity_id"],
                    "hvac_mode": "heat"
                })
            elif "cool" in command or "ac" in command:
                await self.call_service("climate", "set_hvac_mode", {
                    "entity_id": entity["entity_id"],
                    "hvac_mode": "cool"
                })
            elif "off" in command:
                await self.call_service("climate", "set_hvac_mode", {
                    "entity_id": entity["entity_id"],
                    "hvac_mode": "off"
                })
            elif temp_match:
                await self.call_service("climate", "set_temperature", {
                    "entity_id": entity["entity_id"],
                    "temperature": int(temp_match.group(1))
                })
                return f"Set temperature to {temp_match.group(1)}°"
        
        return "Climate adjusted"
    
    async def _control_locks(self, command: str) -> str:
        """Control locks."""
        entities = await self.list_entities(domain="lock")
        if not entities:
            return "No locks found"
        
        for entity in entities:
            if "unlock" in command:
                await self.call_service("lock", "unlock", {"entity_id": entity["entity_id"]})
            else:
                await self.call_service("lock", "lock", {"entity_id": entity["entity_id"]})
        
        action = "unlocked" if "unlock" in command else "locked"
        return f"{action.capitalize()} {len(entities)} lock(s)"
    
    async def _activate_scene(self, command: str) -> str:
        """Activate a scene."""
        entities = await self.list_entities(domain="scene")
        for entity in entities:
            if entity["name"].lower().replace(" ", "_") in command.replace(" ", "_"):
                await self.call_service("scene", "turn_on", {"entity_id": entity["entity_id"]})
                return f"Activated scene: {entity['name']}"
        return "Scene not found"