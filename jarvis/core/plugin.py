"""Plugin system - every capability is a plugin."""
from __future__ import annotations
import asyncio
import inspect
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Callable, Dict, List, Optional, Set, Type
import logging
import importlib.util
from pathlib import Path

from .events import EventBus, Event, EventPriority, get_event_bus
from .config import get_settings

logger = logging.getLogger(__name__)


@dataclass
class PluginManifest:
    """Plugin metadata."""
    name: str
    version: str
    description: str
    author: str = ""
    dependencies: List[str] = field(default_factory=list)  # Other plugin names
    provides: List[str] = field(default_factory=list)  # Capabilities this plugin provides
    requires: List[str] = field(default_factory=list)  # Capabilities required from other plugins
    config_schema: Dict[str, Any] = field(default_factory=dict)
    auto_start: bool = True
    tags: List[str] = field(default_factory=list)


class PluginCapability:
    """Represents a capability a plugin provides."""
    def __init__(self, name: str, description: str, handler: Callable, schema: Dict = None):
        self.name = name
        self.description = description
        self.handler = handler
        self.schema = schema or {}


class BasePlugin(ABC):
    """
    Base class for all JARVIS plugins.
    Plugins are self-contained capabilities that register event handlers and provide functions.
    """
    
    def __init__(self, name: str = None):
        # Create manifest first to get the name
        self.manifest = self._create_manifest()
        self.name = name or self.manifest.name or self.__class__.__name__.lower().replace("plugin", "")
        self.event_bus: EventBus = get_event_bus()
        self.settings = get_settings()
        self._subscriptions: List[str] = []
        self._capabilities: Dict[str, PluginCapability] = {}
        self._started = False
        self._health_status = "unknown"
        self._last_heartbeat = datetime.now()
    
    @abstractmethod
    def _create_manifest(self) -> PluginManifest:
        """Return plugin metadata."""
        pass
    
    @abstractmethod
    async def initialize(self) -> bool:
        """Initialize plugin resources. Return True if successful."""
        pass
    
    @abstractmethod
    async def shutdown(self) -> None:
        """Clean up resources."""
        pass
    
    async def start(self) -> bool:
        """Start the plugin."""
        if self._started:
            return True
        
        logger.info(f"Starting plugin: {self.name}")
        success = await self.initialize()
        if success:
            self._started = True
            self._health_status = "healthy"
            await self._register_capabilities()
            await self.on_start()
            logger.info(f"Plugin started: {self.name}")
        else:
            self._health_status = "failed"
            logger.error(f"Plugin failed to start: {self.name}")
        return success
    
    async def stop(self) -> None:
        """Stop the plugin."""
        if not self._started:
            return
        
        logger.info(f"Stopping plugin: {self.name}")
        await self.on_stop()
        await self.shutdown()
        
        # Unsubscribe all event handlers
        for sub_id in self._subscriptions:
            self.event_bus.unsubscribe(sub_id)
        self._subscriptions.clear()
        self._capabilities.clear()
        self._started = False
        self._health_status = "stopped"
        logger.info(f"Plugin stopped: {self.name}")
    
    async def on_start(self) -> None:
        """Called after successful initialization. Override for post-start logic."""
        pass
    
    async def on_stop(self) -> None:
        """Called before shutdown. Override for cleanup logic."""
        pass
    
    # Event subscription helpers
    def on_event(
        self,
        event_type: str,
        handler: Callable = None,
        filter_fn: Callable[[Event], bool] = None,
        priority: EventPriority = EventPriority.NORMAL,
        once: bool = False
    ):
        """Decorator or method to subscribe to events."""
        def decorator(fn):
            sub_id = self.event_bus.subscribe(
                event_type, fn, filter_fn, priority, once
            )
            self._subscriptions.append(sub_id)
            return fn
        
        if handler:
            return decorator(handler)
        return decorator
    
    def off_event(self, subscription_id: str) -> bool:
        """Unsubscribe from an event."""
        if subscription_id in self._subscriptions:
            self._subscriptions.remove(subscription_id)
            return self.event_bus.unsubscribe(subscription_id)
        return False
    
    async def emit(self, event_type: str, data: Dict[str, Any] = None, priority: EventPriority = EventPriority.NORMAL):
        """Emit an event from this plugin."""
        event = Event(
            type=event_type,
            data=data or {},
            source=self.name,
            priority=priority
        )
        return await self.event_bus.emit(event)
    
    async def emit_sync(self, event_type: str, data: Dict[str, Any] = None, priority: EventPriority = EventPriority.NORMAL):
        """Emit and wait for handlers."""
        event = Event(
            type=event_type,
            data=data or {},
            source=self.name,
            priority=priority
        )
        return await self.event_bus.emit_sync(event)
    
    # Capability registration
    @classmethod
    def provides(cls, name: str, description: str, schema: Dict = None):
        """Decorator to register a capability this plugin provides.
        Use as @MyPlugin.provides("name", "description") on instance methods.
        """
        def decorator(fn):
            # Store on the function for later registration
            fn._jarvis_capability = {
                "name": name,
                "description": description,
                "schema": schema
            }
            return fn
        return decorator
    
    async def _register_capabilities(self):
        """Register capabilities with the capability registry."""
        from .capabilities import get_capability_registry
        registry = get_capability_registry()
        
        # Register from _capabilities dict (legacy)
        for cap in self._capabilities.values():
            registry.register(self.name, cap)
        
        # Register from decorated methods
        for attr_name in dir(self):
            attr = getattr(self, attr_name)
            if callable(attr) and hasattr(attr, '_jarvis_capability'):
                cap_info = attr._jarvis_capability
                cap = PluginCapability(
                    cap_info["name"],
                    cap_info["description"],
                    attr,
                    cap_info["schema"]
                )
                self._capabilities[cap_info["name"]] = cap
                registry.register(self.name, cap)
    
    def get_capability(self, name: str) -> Optional[PluginCapability]:
        """Get a capability this plugin provides."""
        return self._capabilities.get(name)
    
    def list_capabilities(self) -> List[PluginCapability]:
        """List all capabilities this plugin provides."""
        return list(self._capabilities.values())
    
    # Health & monitoring
    def heartbeat(self):
        """Call periodically to indicate liveness."""
        self._last_heartbeat = datetime.now()
        self._health_status = "healthy"
    
    def get_health(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "status": self._health_status,
            "started": self._started,
            "last_heartbeat": self._last_heartbeat.isoformat(),
            "capabilities": list(self._capabilities.keys()),
            "subscriptions": len(self._subscriptions),
        }
    
    # Config access
    def get_config(self, key: str, default: Any = None) -> Any:
        """Get plugin-specific config from settings."""
        return getattr(self.settings, self.name, {}).get(key, default)


class PluginManager:
    """Manages plugin lifecycle, discovery, and dependency resolution."""
    
    def __init__(self):
        self.plugins: Dict[str, BasePlugin] = {}
        self._load_order: List[str] = []
        self.event_bus = get_event_bus()
    
    def discover_plugins(self, directories: List[str]) -> List[Type[BasePlugin]]:
        """Discover plugin classes in directories."""
        plugin_classes = []
        
        for dir_path in directories:
            path = Path(dir_path)
            if not path.exists():
                logger.warning(f"Plugin directory not found: {dir_path}")
                continue
            
            for py_file in path.rglob("*.py"):
                if py_file.name.startswith("_"):
                    continue
                try:
                    module_name = py_file.stem
                    spec = importlib.util.spec_from_file_location(module_name, py_file)
                    module = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(module)
                    
                    for attr_name in dir(module):
                        attr = getattr(module, attr_name)
                        if (inspect.isclass(attr) and 
                            issubclass(attr, BasePlugin) and 
                            attr is not BasePlugin):
                            plugin_classes.append(attr)
                            logger.debug(f"Discovered plugin: {attr.__name__} in {py_file}")
                except Exception as e:
                    logger.error(f"Failed to load plugin from {py_file}: {e}")
        
        return plugin_classes
    
    def register_plugin(self, plugin_class: Type[BasePlugin], config: Dict = None) -> BasePlugin:
        """Instantiate and register a plugin."""
        plugin = plugin_class()
        if config:
            # Apply config overrides
            for key, value in config.items():
                setattr(plugin, key, value)
        
        self.plugins[plugin.name] = plugin
        logger.info(f"Registered plugin: {plugin.name} v{plugin.manifest.version}")
        return plugin
    
    def resolve_dependencies(self, enabled_plugins: List[str]) -> List[str]:
        """Topological sort to resolve plugin dependencies."""
        # Build dependency graph
        graph = {name: set() for name in enabled_plugins}
        provides_map = {}
        
        for name in enabled_plugins:
            if name not in self.plugins:
                continue
            plugin = self.plugins[name]
            for dep in plugin.manifest.dependencies:
                if dep in enabled_plugins:
                    graph[name].add(dep)
            for prov in plugin.manifest.provides:
                provides_map[prov] = name
        
        # Resolve 'requires' capabilities
        for name in enabled_plugins:
            if name not in self.plugins:
                continue
            plugin = self.plugins[name]
            for req in plugin.manifest.requires:
                if req in provides_map and provides_map[req] != name:
                    graph[name].add(provides_map[req])
        
        # Topological sort (Kahn's algorithm)
        in_degree = {name: 0 for name in enabled_plugins}
        for name, deps in graph.items():
            for dep in deps:
                in_degree[dep] += 1
        
        queue = [name for name, deg in in_degree.items() if deg == 0]
        result = []
        
        while queue:
            name = queue.pop(0)
            result.append(name)
            for dep in graph[name]:
                in_degree[dep] -= 1
                if in_degree[dep] == 0:
                    queue.append(dep)
        
        if len(result) != len(enabled_plugins):
            # Circular dependency - fallback to alphabetical
            logger.warning("Circular dependency detected, using fallback order")
            return sorted(enabled_plugins)
        
        return result
    
    async def start_all(self, enabled_plugins: List[str] = None) -> Dict[str, bool]:
        """Start plugins in dependency order."""
        if enabled_plugins is None:
            enabled_plugins = [p for p in self.plugins if self.plugins[p].manifest.auto_start]
        
        load_order = self.resolve_dependencies(enabled_plugins)
        self._load_order = load_order
        
        results = {}
        for name in load_order:
            if name not in self.plugins:
                logger.warning(f"Plugin not found: {name}")
                results[name] = False
                continue
            
            plugin = self.plugins[name]
            results[name] = await plugin.start()
            
            if not results[name]:
                logger.warning(f"Plugin {name} failed to start, continuing with others")
                # Don't cascade failures - each plugin is independent
        
        return results
    
    async def stop_all(self) -> None:
        """Stop all plugins in reverse order."""
        for name in reversed(self._load_order):
            if name in self.plugins:
                await self.plugins[name].stop()
    
    def get_plugin(self, name: str) -> Optional[BasePlugin]:
        return self.plugins.get(name)
    
    def list_plugins(self) -> List[Dict[str, Any]]:
        return [p.get_health() for p in self.plugins.values()]


# Global plugin manager
_plugin_manager: Optional[PluginManager] = None


def get_plugin_manager() -> PluginManager:
    global _plugin_manager
    if _plugin_manager is None:
        _plugin_manager = PluginManager()
    return _plugin_manager