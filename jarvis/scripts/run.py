#!/usr/bin/env python3
"""
JARVIS Run Script
Starts JARVIS with proper environment.
"""
import asyncio
import sys
import os
from pathlib import Path

# Add project root to path
ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

# Load .env if exists
env_path = ROOT / ".env"
if env_path.exists():
    from dotenv import load_dotenv
    load_dotenv(env_path)
    print(f"Loaded environment from {env_path}")

# Set default environment variables
os.environ.setdefault("PYTHONPATH", str(ROOT))
os.environ.setdefault("JARVIS_CONFIG", str(ROOT / "config/settings.yaml"))

from main import main

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nShutdown requested")
    except Exception as e:
        print(f"Fatal error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)