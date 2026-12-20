#!/usr/bin/env python3
"""
JARVIS - Advanced AI Assistant
Main entry point
"""
from __future__ import annotations
import asyncio
import logging
import signal
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

from core.config import Settings, get_settings, reload_settings
from core.events import get_event_bus
from core.plugin import get_plugin_manager, PluginManager
from core.capabilities import get_capability_registry
from core.llm import get_llm_agent
from memory.manager import get_memory_manager, MemoryManager
from voice.pipeline import VoicePipeline


# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)-20s | %(message)s",
    datefmt="%H:%M:%S"
)
logger = logging.getLogger("jarvis")


class JARVIS:
    """Main JARVIS application."""
    
    def __init__(self, config_path: str = "config/settings.yaml"):
        self.config_path = Path(config_path)
        self.settings: Settings = None
        self.event_bus = get_event_bus()
        self.plugin_manager: PluginManager = get_plugin_manager()
        self.capability_registry = get_capability_registry()
        self.memory: MemoryManager = None
        self.llm_agent = None
        self.voice: VoicePipeline = None
        self._running = False
        self._shutdown_event = asyncio.Event()
    
    async def initialize(self) -> bool:
        """Initialize all systems."""
        logger.info("=" * 50)
        logger.info("Initializing JARVIS...")
        logger.info("=" * 50)
        
        # Load config
        try:
            self.settings = Settings.load(self.config_path)
            logger.info(f"Config loaded: {self.config_path}")
        except FileNotFoundError:
            logger.error(f"Config not found: {self.config_path}")
            return False
        
        # Start event bus
        await self.event_bus.start()
        
        # Initialize memory
        self.memory = MemoryManager(self.settings)
        logger.info("Memory system initialized")
        
        # Discover and load plugins
        await self._load_plugins()
        
        # Initialize LLM agent
        self.llm_agent = get_llm_agent(
            config=self.settings,
            memory=self.memory,
            capabilities=self.capability_registry
        )
        logger.info(f"LLM agent initialized: {self.llm_agent.client.get_model_info()}")
        
        # Initialize voice pipeline
        self.voice = VoicePipeline(self.settings)
        self._setup_voice_callbacks()
        logger.info("Voice pipeline initialized")
        
        logger.info("JARVIS initialization complete")
        return True
    
    async def _load_plugins(self):
        """Discover and load plugins."""
        plugin_dirs = self.settings.plugins.directories
        plugin_classes = self.plugin_manager.discover_plugins(plugin_dirs)
        
        # Register all discovered plugins
        for plugin_class in plugin_classes:
            self.plugin_manager.register_plugin(plugin_class)
        
        # Start enabled plugins
        enabled = self.settings.plugins.enabled
        results = await self.plugin_manager.start_all(enabled)
        
        for name, success in results.items():
            status = "✓" if success else "✗"
            logger.info(f"  {status} Plugin: {name}")
        
        # Log loaded capabilities
        caps = self.capability_registry.list_capabilities()
        logger.info(f"Capabilities loaded: {len(caps)}")
        for cap in caps:
            logger.debug(f"  - {cap['name']}: {cap['description']}")
    
    def _setup_voice_callbacks(self):
        """Wire up voice pipeline to agent."""
        self.voice.on("on_transcript", self._on_transcript)
        self.voice.on("on_wake", lambda kw: logger.info(f"Wake word: {kw}"))
    
    async def _on_transcript(self, result):
        """Handle transcribed speech."""
        if not result.text.strip():
            return
        
        logger.info(f"Processing: {result.text}")
        
        # Process through LLM agent
        try:
            response = await self.llm_agent.process(result.text)
            
            # Speak response
            if response:
                await self.voice.speak(response)
                
                # Record episode
                self.memory.record_episode(
                    "voice_interaction",
                    f"User: {result.text} | JARVIS: {response[:100]}",
                    {"transcript": result.text, "response": response, "confidence": result.confidence}
                )
        except Exception as e:
            logger.error(f"Processing failed: {e}")
            await self.voice.speak("I encountered an error processing that.")
    
    async def start(self):
        """Start JARVIS."""
        if self._running:
            return
        
        self._running = True
        await self.voice.start()
        
        # Start proactive intelligence
        asyncio.create_task(self._proactive_loop())
        
        logger.info("JARVIS is running. Say 'Jarvis' to activate.")
        
        # Wait for shutdown
        await self._shutdown_event.wait()
    
    async def _proactive_loop(self):
        """Background proactive intelligence loop."""
        if not self.settings.proactive.enabled:
            return
        
        interval = self.settings.proactive.suggestion_interval_minutes * 60
        
        while self._running:
            await asyncio.sleep(interval)
            if not self._running:
                break
            
            try:
                await self._run_proactive_checks()
            except Exception as e:
                logger.error(f"Proactive check failed: {e}")
    
    async def _run_proactive_checks(self):
        """Run proactive intelligence checks."""
        # Emit event for plugins to handle
        await self.event_bus.emit_sync(
            type="jarvis.proactive.check",
            data={"timestamp": asyncio.get_event_loop().time()}
        )
        
        # Check for patterns, suggestions, etc.
        # This is where autonomous actions would trigger
        logger.debug("Proactive check completed")
    
    async def shutdown(self):
        """Graceful shutdown."""
        logger.info("Shutting down JARVIS...")
        self._running = False
        
        # Stop voice
        if self.voice:
            await self.voice.stop()
        
        # Stop plugins
        await self.plugin_manager.stop_all()
        
        # Stop event bus
        await self.event_bus.stop()
        
        # Cleanup
        if self.voice:
            self.voice.cleanup()
        
        self._shutdown_event.set()
        logger.info("JARVIS shutdown complete")
    
    def handle_signal(self, sig, frame):
        """Handle shutdown signals."""
        logger.info(f"Received signal {sig}, shutting down...")
        asyncio.create_task(self.shutdown())


async def main():
    """Main entry point."""
    jarvis = JARVIS()
    
    # Setup signal handlers
    loop = asyncio.get_event_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, jarvis.handle_signal, sig, None)
    
    # Initialize
    if not await jarvis.initialize():
        logger.error("Initialization failed")
        return 1
    
    # Run
    try:
        await jarvis.start()
    except Exception as e:
        logger.error(f"Runtime error: {e}")
        return 1
    finally:
        await jarvis.shutdown()
    
    return 0


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)