"""Capability registry - bridges plugins to LLM function calling."""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional
import json
import logging

logger = logging.getLogger(__name__)


@dataclass
class CapabilitySpec:
    """OpenAI-compatible function specification."""
    name: str
    description: str
    parameters: Dict[str, Any]  # JSON Schema
    plugin_name: str
    handler: Callable


class CapabilityRegistry:
    """
    Registry of all capabilities across plugins.
    Generates function calling schemas for the LLM.
    """
    
    def __init__(self):
        self._capabilities: Dict[str, CapabilitySpec] = {}
        self._plugin_capabilities: Dict[str, List[str]] = {}
    
    def register(self, plugin_name: str, capability) -> None:
        """Register a capability from a plugin."""
        # Convert PluginCapability to CapabilitySpec
        schema = capability.schema or self._infer_schema(capability.handler)
        
        spec = CapabilitySpec(
            name=f"{plugin_name}.{capability.name}",
            description=capability.description,
            parameters=schema,
            plugin_name=plugin_name,
            handler=capability.handler
        )
        
        self._capabilities[spec.name] = spec
        
        if plugin_name not in self._plugin_capabilities:
            self._plugin_capabilities[plugin_name] = []
        self._plugin_capabilities[plugin_name].append(spec.name)
        
        logger.debug(f"Registered capability: {spec.name}")
    
    def unregister_plugin(self, plugin_name: str) -> None:
        """Remove all capabilities from a plugin."""
        for cap_name in self._plugin_capabilities.get(plugin_name, []):
            self._capabilities.pop(cap_name, None)
        self._plugin_capabilities.pop(plugin_name, None)
    
    def get_capability(self, name: str) -> Optional[CapabilitySpec]:
        return self._capabilities.get(name)
    
    def get_all_specs(self) -> List[Dict[str, Any]]:
        """Get OpenAI-compatible function specifications for all capabilities."""
        return [
            {
                "name": cap.name,
                "description": cap.description,
                "parameters": cap.parameters
            }
            for cap in self._capabilities.values()
        ]
    
    def get_specs_for_plugins(self, plugin_names: List[str]) -> List[Dict[str, Any]]:
        """Get specs only for specific plugins."""
        specs = []
        for name in plugin_names:
            for cap_name in self._plugin_capabilities.get(name, []):
                cap = self._capabilities.get(cap_name)
                if cap:
                    specs.append({
                        "name": cap.name,
                        "description": cap.description,
                        "parameters": cap.parameters
                    })
        return specs
    
    async def execute(self, name: str, arguments: Dict[str, Any]) -> Any:
        """Execute a capability by name."""
        cap = self._capabilities.get(name)
        if not cap:
            raise ValueError(f"Capability not found: {name}")
        
        try:
            if hasattr(cap.handler, '__call__'):
                import asyncio
                if asyncio.iscoroutinefunction(cap.handler):
                    return await cap.handler(**arguments)
                else:
                    return cap.handler(**arguments)
        except Exception as e:
            logger.error(f"Capability {name} execution failed: {e}")
            raise
    
    def list_capabilities(self, plugin_name: str = None) -> List[Dict[str, Any]]:
        """List capabilities, optionally filtered by plugin."""
        if plugin_name:
            return [
                {"name": c.name, "description": c.description}
                for c in self._capabilities.values()
                if c.plugin_name == plugin_name
            ]
        return [
            {"name": c.name, "description": c.description, "plugin": c.plugin_name}
            for c in self._capabilities.values()
        ]
    
    def _infer_schema(self, handler: Callable) -> Dict[str, Any]:
        """Infer JSON schema from function signature."""
        import inspect
        sig = inspect.signature(handler)
        properties = {}
        required = []
        
        for param_name, param in sig.parameters.items():
            if param_name in ('self', 'cls', 'args', 'kwargs'):
                continue
            
            param_type = "string"
            if param.annotation != inspect.Parameter.empty:
                if param.annotation == int:
                    param_type = "integer"
                elif param.annotation == float:
                    param_type = "number"
                elif param.annotation == bool:
                    param_type = "boolean"
                elif param.annotation == list:
                    param_type = "array"
                elif param.annotation == dict:
                    param_type = "object"
            
            properties[param_name] = {"type": param_type}
            
            if param.default == inspect.Parameter.empty:
                required.append(param_name)
        
        return {
            "type": "object",
            "properties": properties,
            "required": required
        }


# Global registry
_registry: Optional[CapabilityRegistry] = None


def get_capability_registry() -> CapabilityRegistry:
    global _registry
    if _registry is None:
        _registry = CapabilityRegistry()
    return _registry