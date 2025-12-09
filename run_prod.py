#!/usr/bin/env python3
"""
Production server script for Plant Analysis Tool.
Runs the FastAPI backend in read-only mode with static file serving.
"""

import os
import sys
import uvicorn
from pathlib import Path

def main():
    """Run production server"""
    # Set read-only mode
    os.environ["READ_ONLY_MODE"] = "true"
    
    # Set default port if not specified
    port = int(os.environ.get("PORT", 8000))
    host = os.environ.get("HOST", "0.0.0.0")
    
    # Check if frontend is built
    project_root = Path(__file__).parent
    frontend_dist = project_root / "frontend" / "dist"
    
    if not frontend_dist.exists():
        print("⚠️  Warning: Frontend not built!")
        print("   Run: python build_prod.py")
        print("   Continuing with API-only mode...")
    
    # Check if database exists
    db_path = project_root / "local_plant_dev.db"
    if not db_path.exists():
        print("⚠️  Warning: Database file not found!")
        print(f"   Expected: {db_path}")
        print("   The application will create an empty database.")
    
    print("=" * 60)
    print("🚀 Starting Plant Analysis Tool (Read-Only Mode)")
    print("=" * 60)
    print(f"   Host: {host}")
    print(f"   Port: {port}")
    print(f"   Read-Only Mode: Enabled")
    print(f"   Database: {db_path}")
    print(f"   Frontend: {'✅ Built' if frontend_dist.exists() else '❌ Not built'}")
    print("=" * 60)
    print(f"\n🌐 Server starting at http://{host}:{port}")
    print(f"   API: http://{host}:{port}/api")
    print(f"   Frontend: http://{host}:{port}/")
    print("\n💡 To make it public, run in another terminal:")
    print(f"   ngrok http {port}")
    print("\n" + "=" * 60 + "\n")
    
    # Run uvicorn
    uvicorn.run(
        "backend.main:app",
        host=host,
        port=port,
        log_level="info",
        reload=False  # Production mode, no reload
    )

if __name__ == "__main__":
    main()



