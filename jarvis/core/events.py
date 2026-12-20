"""Event bus - the nervous system of JARVIS."""
from __future__ import annotations
import asyncio
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Callable, Dict, List, Optional, Set
from enum import Enum
import uuid
import logging

logger = logging.getLogger(__name__)


class EventPriority(Enum):
    LOW = 0
    NORMAL = 50
    HIGH = 100
    CRITICAL = 200


@dataclass
class Event:
    """Core event structure."""
    type: str
    data: Dict[str, Any] = field(default_factory=dict)
    source: str = ""
    timestamp: datetime = field(default_factory=datetime.now)
    event_id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    priority: EventPriority = EventPriority.NORMAL
    correlation_id: Optional[str] = None  # For tracking request-response chains
    
    def __lt__(self, other: "Event") -> bool:
        return self.priority.value > other.priority.value  # Higher priority first


@dataclass
class EventSubscription:
    """Represents an event handler subscription."""
    event_type: str
    handler: Callable
    filter_fn: Optional[Callable[[Event], bool]] = None
    priority: EventPriority = EventPriority.NORMAL
    once: bool = False
    subscription_id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])


class EventBus:
    """
    Async event bus with priority queue, filters, and wildcard subscriptions.
    All plugin communication goes through here.
    """
    
    def __init__(self):
        self._subscriptions: Dict[str, List[EventSubscription]] = defaultdict(list)
        self._wildcard_subscriptions: List[EventSubscription] = []
        self._queue: asyncio.PriorityQueue = asyncio.PriorityQueue()
        self._running = False
        self._worker_task: Optional[asyncio.Task] = None
        self._event_history: List[Event] = []
        self._max_history = 1000
    
    async def start(self):
        """Start the event processing loop."""
        if self._running:
            return
        self._running = True
        self._worker_task = asyncio.create_task(self._process_loop())
        logger.info("Event bus started")
    
    async def stop(self):
        """Stop the event bus gracefully."""
        self._running = False
        if self._worker_task:
            self._worker_task.cancel()
            try:
                await self._worker_task
            except asyncio.CancelledError:
                pass
        logger.info("Event bus stopped")
    
    def subscribe(
        self,
        event_type: str,
        handler: Callable,
        filter_fn: Optional[Callable[[Event], bool]] = None,
        priority: EventPriority = EventPriority.NORMAL,
        once: bool = False
    ) -> str:
        """Subscribe to an event type. Returns subscription ID for unsubscribing."""
        sub = EventSubscription(
            event_type=event_type,
            handler=handler,
            filter_fn=filter_fn,
            priority=priority,
            once=once
        )
        if event_type == "*":
            self._wildcard_subscriptions.append(sub)
        else:
            self._subscriptions[event_type].append(sub)
        
        # Sort by priority (highest first)
        self._subscriptions[event_type].sort(key=lambda s: s.priority.value, reverse=True)
        self._wildcard_subscriptions.sort(key=lambda s: s.priority.value, reverse=True)
        
        logger.debug(f"Subscribed {sub.subscription_id} to {event_type}")
        return sub.subscription_id
    
    def unsubscribe(self, subscription_id: str) -> bool:
        """Unsubscribe by subscription ID."""
        for event_type, subs in self._subscriptions.items():
            for i, sub in enumerate(subs):
                if sub.subscription_id == subscription_id:
                    subs.pop(i)
                    logger.debug(f"Unsubscribed {subscription_id} from {event_type}")
                    return True
        
        for i, sub in enumerate(self._wildcard_subscriptions):
            if sub.subscription_id == subscription_id:
                self._wildcard_subscriptions.pop(i)
                logger.debug(f"Unsubscribed {subscription_id} from wildcard")
                return True
        return False
    
    async def emit(self, event: Event) -> List[Any]:
        """Emit an event and wait for all handlers to complete. Returns results."""
        await self._queue.put((event.priority.value, event.event_id, event))
        return []  # Results collected async, use wait_for_results if needed
    
    async def emit_sync(self, event: Event) -> List[Any]:
        """Emit event and wait for all handlers. Returns list of results."""
        results = []
        handlers = self._get_handlers(event)
        
        for sub in handlers:
            if sub.filter_fn and not sub.filter_fn(event):
                continue
            try:
                if asyncio.iscoroutinefunction(sub.handler):
                    result = await sub.handler(event)
                else:
                    result = sub.handler(event)
                results.append(result)
                
                if sub.once:
                    self.unsubscribe(sub.subscription_id)
            except Exception as e:
                logger.error(f"Handler {sub.subscription_id} failed for {event.type}: {e}")
                results.append(e)
        
        return results
    
    def _get_handlers(self, event: Event) -> List[EventSubscription]:
        handlers = self._subscriptions.get(event.type, []).copy()
        handlers.extend(self._wildcard_subscriptions)
        handlers.sort(key=lambda s: s.priority.value, reverse=True)
        return handlers
    
    async def _process_loop(self):
        """Background event processing loop."""
        while self._running:
            try:
                _, _, event = await asyncio.wait_for(self._queue.get(), timeout=0.1)
                await self._dispatch(event)
                self._queue.task_done()
            except asyncio.TimeoutError:
                continue
            except Exception as e:
                logger.error(f"Event loop error: {e}")
    
    async def _dispatch(self, event: Event):
        """Dispatch event to all matching handlers."""
        self._event_history.append(event)
        if len(self._event_history) > self._max_history:
            self._event_history.pop(0)
        
        handlers = self._get_handlers(event)
        
        for sub in handlers:
            if sub.filter_fn and not sub.filter_fn(event):
                continue
            try:
                if asyncio.iscoroutinefunction(sub.handler):
                    asyncio.create_task(self._safe_call(sub, event))
                else:
                    asyncio.create_task(self._safe_call_sync(sub, event))
                
                if sub.once:
                    self.unsubscribe(sub.subscription_id)
            except Exception as e:
                logger.error(f"Failed to schedule handler {sub.subscription_id}: {e}")
    
    async def _safe_call(self, sub: EventSubscription, event: Event):
        try:
            await sub.handler(event)
        except Exception as e:
            logger.error(f"Handler {sub.subscription_id} failed for {event.type}: {e}")
    
    async def _safe_call_sync(self, sub: EventSubscription, event: Event):
        try:
            sub.handler(event)
        except Exception as e:
            logger.error(f"Handler {sub.subscription_id} failed for {event.type}: {e}")
    
    def get_history(self, event_type: Optional[str] = None, limit: int = 100) -> List[Event]:
        """Get recent event history."""
        history = self._event_history
        if event_type:
            history = [e for e in history if e.type == event_type]
        return history[-limit:]


# Global event bus instance
_event_bus: Optional[EventBus] = None


def get_event_bus() -> EventBus:
    global _event_bus
    if _event_bus is None:
        _event_bus = EventBus()
    return _event_bus


# Convenience functions
async def emit(event_type: str, data: Dict[str, Any] = None, source: str = "", priority: EventPriority = EventPriority.NORMAL, correlation_id: str = None):
    event = Event(type=event_type, data=data or {}, source=source, priority=priority, correlation_id=correlation_id)
    return await get_event_bus().emit(event)

async def emit_sync(event_type: str, data: Dict[str, Any] = None, source: str = "", priority: EventPriority = EventPriority.NORMAL, correlation_id: str = None):
    event = Event(type=event_type, data=data or {}, source=source, priority=priority, correlation_id=correlation_id)
    return await get_event_bus().emit_sync(event)

def on(event_type: str, handler: Callable, filter_fn: Callable = None, priority: EventPriority = EventPriority.NORMAL, once: bool = False):
    return get_event_bus().subscribe(event_type, handler, filter_fn, priority, once)

def off(subscription_id: str):
    return get_event_bus().unsubscribe(subscription_id)