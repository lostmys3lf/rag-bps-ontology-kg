#!/usr/bin/env python
"""
Simple direct server start - avoid multiprocessing issues
"""
if __name__ == "__main__":
    print("🚀 Starting BPS Indonesia RAG QA System (Direct Mode)")
    print("=" * 55)
    
    try:
        # Import app
        print("📦 Loading application...")
        from app.main import app
        print("✅ Application loaded successfully")
        
        # Start server directly
        import uvicorn
        print("🌐 Starting server on http://127.0.0.1:8000")
        print("📝 Press Ctrl+C to stop")
        print("=" * 55)
        
        # Use direct run (no multiprocessing)
        uvicorn.run(
            app, 
            host="127.0.0.1", 
            port=8000, 
            reload=False,  # Disable reload to avoid multiprocessing
            access_log=True,
            log_level="info"
        )
        
    except KeyboardInterrupt:
        print("\n👋 Server stopped by user")
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
