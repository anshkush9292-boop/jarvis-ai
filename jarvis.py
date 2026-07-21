import sys
import os
import webbrowser
import threading
import time
import socket
import uvicorn
from dotenv import load_dotenv

# Ensure terminal uses UTF-8 encoding
try:
    sys.stdout.reconfigure(encoding='utf-8')
    sys.stderr.reconfigure(encoding='utf-8')
except Exception:
    os.environ['PYTHONIOENCODING'] = 'utf-8'

# Load environment configurations
load_dotenv()

# Add project root directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def open_browser_tab():
    # Wait for server to bind to port 8000
    time.sleep(0.5)
    print("[JARVIS] Autolaunching browser at http://localhost:8000/")
    webbrowser.open("http://localhost:8000/")

def main():
    # Parse CLI launch flags
    open_browser = True
    if "--no-browser" in sys.argv:
        open_browser = False
    elif "--open-browser" in sys.argv:
        open_browser = True
        
    # Start browser tab asynchronously
    if open_browser:
        threading.Thread(target=open_browser_tab, daemon=True).start()
        
    # Get local IP for mobile access
    local_ip = "127.0.0.1"
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        local_ip = s.getsockname()[0]
        s.close()
    except Exception:
        pass
        
    print(f"\n========================================================")
    print(f"[JARVIS] Initializing FastAPI server")
    print(f"[JARVIS] Local access: http://localhost:8000")
    print(f"[JARVIS] Mobile access (same WiFi): http://{local_ip}:8000")
    print(f"========================================================\n")
    
    # Run uvicorn server on 0.0.0.0 to allow mobile access
    uvicorn.run("server:app", host="0.0.0.0", port=8000, reload=False, log_level="warning")

if __name__ == "__main__":
    main()
