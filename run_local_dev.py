#!/usr/bin/env python3
"""
Local Development Server Runner
This script sets up and runs the FastAPI backend locally for development.
Much faster than Docker Compose for testing API calls and database operations.
"""

import os
import sys
import subprocess
import argparse
from pathlib import Path

def setup_environment():
    """Set up the local development environment"""
    print("🚀 Setting up local development environment...")
    
    # Set environment variables
    env_file = Path(".env.local")
    if env_file.exists():
        print(f"📄 Loading environment variables from {env_file}")
        # Load environment variables from .env.local
        with open(env_file, 'r') as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#') and '=' in line:
                    key, value = line.split('=', 1)
                    os.environ[key] = value
    else:
        print("⚠️  No .env.local file found. Using default environment variables.")
    
    # Set Python path
    project_root = Path(__file__).parent.absolute()
    python_path = f"{project_root}:{project_root}/backend:{project_root}/services:{project_root}/src"
    os.environ['PYTHONPATH'] = python_path
    
    print(f"✅ Environment setup complete")
    print(f"📁 Project root: {project_root}")
    print(f"🐍 Python path: {python_path}")

def check_dependencies():
    """Check if required dependencies are installed"""
    print("🔍 Checking dependencies...")
    
    try:
        import fastapi
        import uvicorn
        import sqlalchemy
        print("✅ Core dependencies found")
    except ImportError as e:
        print(f"❌ Missing dependency: {e}")
        print("💡 Run: pip install -r requirements-dev.txt")
        return False
    
    return True

def create_database():
    """Create database tables if they don't exist"""
    print("🗄️  Setting up database...")
    
    try:
        # Import database setup
        sys.path.insert(0, str(Path(__file__).parent / "backend"))
        from backend.db.database import create_db_and_tables
        create_db_and_tables()
        print("✅ Database setup complete")
    except Exception as e:
        print(f"❌ Database setup failed: {e}")
        return False
    
    return True

def run_server(host="127.0.0.1", port=8000, reload=True):
    """Run the FastAPI development server"""
    print(f"🌐 Starting FastAPI server on {host}:{port}")
    print(f"🔄 Auto-reload: {'enabled' if reload else 'disabled'}")
    
    try:
        # Change to project root directory
        os.chdir(Path(__file__).parent)
        
        # Run uvicorn
        cmd = [
            "uvicorn", 
            "backend.main:app", 
            "--host", host, 
            "--port", str(port),
            "--log-level", "info"
        ]
        
        if reload:
            cmd.append("--reload")
        
        print(f"🚀 Running: {' '.join(cmd)}")
        subprocess.run(cmd)
        
    except KeyboardInterrupt:
        print("\n👋 Server stopped by user")
    except Exception as e:
        print(f"❌ Server error: {e}")

def main():
    parser = argparse.ArgumentParser(description="Run Plant Analysis Backend locally")
    parser.add_argument("--host", default="127.0.0.1", help="Host to bind to")
    parser.add_argument("--port", type=int, default=8000, help="Port to bind to")
    parser.add_argument("--no-reload", action="store_true", help="Disable auto-reload")
    parser.add_argument("--skip-setup", action="store_true", help="Skip environment setup")
    
    args = parser.parse_args()
    
    if not args.skip_setup:
        setup_environment()
        
        if not check_dependencies():
            sys.exit(1)
        
        if not create_database():
            sys.exit(1)
    
    run_server(
        host=args.host, 
        port=args.port, 
        reload=not args.no_reload
    )

if __name__ == "__main__":
    main()
