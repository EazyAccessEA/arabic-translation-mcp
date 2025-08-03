#!/usr/bin/env python3
"""
Startup script for MCP Core
"""

import sys
import os

# Add the project root to Python path
project_root = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, project_root)

# Import and run MCP Core
from mcp_core.main import app
import uvicorn

if __name__ == "__main__":
    print("🚀 Starting MCP Core...")
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="info") 