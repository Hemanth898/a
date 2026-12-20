"""Calendar plugin - manage events via CalDAV or Google."""
from __future__ import annotations
import asyncio
import logging
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional
import uuid

from core.plugin import BasePlugin, PluginManifest
from core.config import get_settings

logger = logging.getLogger(__name__)


class CalendarPlugin(BasePlugin):
    """Calendar management via CalDAV."""
    
    def _create_manifest(self) -> PluginManifest:
        return PluginManifest(
            name="calendar",
            version="1.0.0",
            description="Manage calendar events via CalDAV",
            author="JARVIS",
            provides=[
                "calendar.list_events", "calendar.create_event", "calendar.update_event",
                "calendar.delete_event", "calendar.get_busy_times", "calendar.find_free_slots"
            ],
            config_schema={
                "provider": {"type": "string", "enum": ["caldav", "google", "outlook"]},
                "url": {"type": "string", "description": "CalDAV URL"},
                "username": {"type": "string"},
                "password": {"type": "string", "format": "password"}
            },
            tags=["productivity", "scheduling"]
        )
    
    async def initialize(self) -> bool:
        self.config = get_settings().calendar
        self.provider = self.config.provider
        self.client = None
        
        if self.provider == "caldav":
            return await self._init_caldav()
        elif self.provider == "google":
            return await self._init_google()
        elif self.provider == "outlook":
            return await self._init_outlook()
        
        logger.warning("Calendar not configured")
        return False
    
    async def _init_caldav(self) -> bool:
        try:
            import caldav
            self.client = caldav.DAVClient(
                url=self.config.url,
                username=self.config.username,
                password=self.config.password
            )
            principal = self.client.principal()
            self.calendars = principal.calendars()
            if not self.calendars:
                logger.error("No calendars found")
                return False
            logger.info(f"CalDAV connected: {len(self.calendars)} calendars")
            return True
        except ImportError:
            logger.error("caldav not installed. Run: pip install caldav")
        except Exception as e:
            logger.error(f"CalDAV init failed: {e}")
        return False
    
    async def _init_google(self) -> bool:
        # Would use google-api-python-client
        logger.warning("Google Calendar not yet implemented")
        return False
    
    async def _init_outlook(self) -> bool:
        # Would use Microsoft Graph
        logger.warning("Outlook Calendar not yet implemented")
        return False
    
    async def shutdown(self):
        pass
    
    def _get_calendar(self):
        """Get default calendar."""
        return self.calendars[0] if self.calendars else None
    
    @BasePlugin.provides("calendar.list_events", "List events in a time range")
    async def list_events(
        self,
        start: str = None,
        end: str = None,
        calendar_id: str = None
    ) -> List[Dict]:
        """List calendar events."""
        cal = self._get_calendar()
        if not cal:
            return []
        
        start_dt = datetime.fromisoformat(start) if start else datetime.now()
        end_dt = datetime.fromisoformat(end) if end else start_dt + timedelta(days=7)
        
        try:
            events = cal.date_search(start_dt, end_dt)
            result = []
            for event in events:
                vevent = event.vobject_instance.vevent
                result.append({
                    "id": getattr(vevent, 'uid', str(uuid.uuid4())),
                    "summary": str(getattr(vevent, 'summary', 'No title')),
                    "description": str(getattr(vevent, 'description', '')),
                    "start": vevent.dtstart.value.isoformat() if hasattr(vevent, 'dtstart') else None,
                    "end": vevent.dtend.value.isoformat() if hasattr(vevent, 'dtend') else None,
                    "location": str(getattr(vevent, 'location', '')),
                    "all_day": getattr(vevent.dtstart.value, 'hour', 0) == 0 and 
                              getattr(vevent.dtend.value, 'hour', 0) == 0 if hasattr(vevent, 'dtstart') else False
                })
            return result
        except Exception as e:
            logger.error(f"List events failed: {e}")
            return []
    
    @BasePlugin.provides("calendar.create_event", "Create a new calendar event")
    async def create_event(
        self,
        summary: str,
        start: str,
        end: str,
        description: str = "",
        location: str = "",
        all_day: bool = False
    ) -> Dict:
        """Create a calendar event."""
        cal = self._get_calendar()
        if not cal:
            return {"error": "No calendar available"}
        
        try:
            start_dt = datetime.fromisoformat(start)
            end_dt = datetime.fromisoformat(end)
            
            event = cal.save_event(
                dtstart=start_dt,
                dtend=end_dt,
                summary=summary,
                description=description,
                location=location
            )
            return {"success": True, "id": event.vobject_instance.vevent.uid.value}
        except Exception as e:
            logger.error(f"Create event failed: {e}")
            return {"error": str(e)}
    
    @BasePlugin.provides("calendar.update_event", "Update an existing event")
    async def update_event(self, event_id: str, updates: Dict) -> bool:
        """Update an event."""
        cal = self._get_calendar()
        if not cal:
            return False
        
        try:
            events = cal.events()
            for event in events:
                if event.vobject_instance.vevent.uid.value == event_id:
                    vevent = event.vobject_instance.vevent
                    if "summary" in updates:
                        vevent.summary.value = updates["summary"]
                    if "description" in updates:
                        vevent.description.value = updates["description"]
                    if "start" in updates:
                        vevent.dtstart.value = datetime.fromisoformat(updates["start"])
                    if "end" in updates:
                        vevent.dtend.value = datetime.fromisoformat(updates["end"])
                    if "location" in updates:
                        vevent.location.value = updates["location"]
                    event.save()
                    return True
            return False
        except Exception as e:
            logger.error(f"Update event failed: {e}")
            return False
    
    @BasePlugin.provides("calendar.delete_event", "Delete an event")
    async def delete_event(self, event_id: str) -> bool:
        """Delete an event."""
        cal = self._get_calendar()
        if not cal:
            return False
        
        try:
            events = cal.events()
            for event in events:
                if event.vobject_instance.vevent.uid.value == event_id:
                    event.delete()
                    return True
            return False
        except Exception as e:
            logger.error(f"Delete event failed: {e}")
            return False
    
    @BasePlugin.provides("calendar.get_busy_times", "Get busy time slots")
    async def get_busy_times(self, start: str, end: str) -> List[Dict]:
        """Get busy periods."""
        events = await self.list_events(start, end)
        busy = []
        for event in events:
            if event["start"] and event["end"]:
                busy.append({
                    "start": event["start"],
                    "end": event["end"],
                    "summary": event["summary"]
                })
        return busy
    
    @BasePlugin.provides("calendar.find_free_slots", "Find free time slots")
    async def find_free_slots(
        self,
        start: str,
        end: str,
        duration_minutes: int = 60,
        work_hours: tuple = (9, 17)
    ) -> List[Dict]:
        """Find available time slots."""
        busy = await self.get_busy_times(start, end)
        start_dt = datetime.fromisoformat(start)
        end_dt = datetime.fromisoformat(end)
        
        # Generate all possible slots
        slots = []
        current = start_dt
        while current + timedelta(minutes=duration_minutes) <= end_dt:
            # Check if within work hours
            if work_hours[0] <= current.hour < work_hours[1]:
                slot_end = current + timedelta(minutes=duration_minutes)
                # Check if slot conflicts with busy
                conflict = False
                for b in busy:
                    b_start = datetime.fromisoformat(b["start"])
                    b_end = datetime.fromisoformat(b["end"])
                    if current < b_end and slot_end > b_start:
                        conflict = True
                        break
                if not conflict:
                    slots.append({
                        "start": current.isoformat(),
                        "end": slot_end.isoformat()
                    })
            current += timedelta(minutes=30)  # 30-min increments
        
        return slots[:10]  # Return first 10 slots