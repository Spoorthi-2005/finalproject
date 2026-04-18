import traceback
import sys
import os

print("Starting debug script...")
try:
    print("Importing app.main...")
    from app.main import app
    print("App imported successfully.")
    import uvicorn
    print("Starting uvicorn on port 8000...")
    uvicorn.run(app, host="127.0.0.1", port=8000, log_level="debug")
except Exception:
    print("CAUGHT EXCEPTION:")
    traceback.print_exc()
