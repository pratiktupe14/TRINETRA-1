import os
import sys
import uvicorn

# Add configs and src to Python path
sys.path.append(os.path.join(os.path.dirname(__file__), 'configs'))
sys.path.append(os.path.join(os.path.dirname(__file__), 'src'))

if __name__ == "__main__":
    from api.main import app
    host = os.getenv("TRINETRA_HOST", "127.0.0.1")
    port = int(os.getenv("TRINETRA_PORT", "8000"))
    print(f"Starting CyberHeal AI Multi-Agent Backend API on http://{host}:{port}...")
    uvicorn.run(app, host=host, port=port)
