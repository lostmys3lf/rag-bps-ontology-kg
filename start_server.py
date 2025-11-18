#!/usr/bin/env python3
"""
Start server with proper error handling
"""
import sys
import os

# Add current directory to Python path
current_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, current_dir)

print("🚀 Starting BPS Knowledge Graph RAG Server...")
print(f"📁 Working directory: {os.getcwd()}")
print(f"🐍 Python path: {sys.path[0]}")

try:
    from kg_rag.working_server import app
    import uvicorn
    
    print("✅ Modules imported successfully")
    print("🌐 Starting server on http://127.0.0.1:5001")
    print("📖 API docs: http://127.0.0.1:5001/docs")
    print("🏥 Health check: http://127.0.0.1:5001/health")
    print("Press Ctrl+C to stop")
    print("-" * 50)
    
    uvicorn.run(
        app,
        host="127.0.0.1",
        port=5001,
        log_level="info",
        reload=False
    )
    
except ImportError as e:
    print(f"❌ Import Error: {e}")
    print("Make sure you're in the right directory")
except Exception as e:
    print(f"❌ Server Error: {e}")
    import traceback
    traceback.print_exc()
finally:
    print("\n🛑 Server stopped")
