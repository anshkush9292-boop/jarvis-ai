import os
import time
import shutil

HOSTS_PATH = r"C:\Windows\System32\drivers\etc\hosts"
REDIRECT_IP = "127.0.0.1"

DISTRACTING_SITES = [
    "facebook.com", "www.facebook.com",
    "instagram.com", "www.instagram.com",
    "youtube.com", "www.youtube.com",
    "twitter.com", "www.twitter.com",
    "x.com", "www.x.com",
    "tiktok.com", "www.tiktok.com",
    "reddit.com", "www.reddit.com"
]

MARKER_START = "# ==== JARVIS FOCUS MODE BLOCK START ====\n"
MARKER_END = "# ==== JARVIS FOCUS MODE BLOCK END ====\n"

# Global Focus State
_focus_state = {
    "is_active": False,
    "start_time": 0.0,
    "duration_seconds": 0,
    "end_time": 0.0,
    "websites_blocked": False,
    "has_admin": False
}

def check_admin_privileges() -> bool:
    """Checks if the server has permissions to write to the Windows hosts file."""
    try:
        if os.path.exists(HOSTS_PATH):
            # Attempt to open hosts in append mode (requires admin)
            with open(HOSTS_PATH, "r+", encoding="utf-8") as f:
                pass
            return True
        return False
    except PermissionError:
        return False
    except Exception:
        return False

def get_focus_status() -> dict:
    """Returns the current status of the focus session and remaining time."""
    now = time.time()
    
    # Auto-stop if session expired
    if _focus_state["is_active"] and now >= _focus_state["end_time"]:
        stop_focus_session()
        
    remaining = 0
    if _focus_state["is_active"]:
        remaining = max(0, int(_focus_state["end_time"] - now))
        
    _focus_state["has_admin"] = check_admin_privileges()
    
    return {
        "is_active": _focus_state["is_active"],
        "duration_seconds": _focus_state["duration_seconds"],
        "remaining_seconds": remaining,
        "websites_blocked": _focus_state["websites_blocked"],
        "has_admin": _focus_state["has_admin"]
    }

def start_focus_session(duration_minutes: int, block_websites: bool = True) -> dict:
    """Starts a focus session and blocks distracting websites if requested and authorized."""
    # Ensure any active session is clean first
    if _focus_state["is_active"]:
        stop_focus_session()
        
    now = time.time()
    duration_seconds = duration_minutes * 60
    
    _focus_state["is_active"] = True
    _focus_state["start_time"] = now
    _focus_state["duration_seconds"] = duration_seconds
    _focus_state["end_time"] = now + duration_seconds
    _focus_state["websites_blocked"] = False
    _focus_state["has_admin"] = check_admin_privileges()
    
    if block_websites:
        if _focus_state["has_admin"]:
            success = _modify_hosts_block(block=True)
            _focus_state["websites_blocked"] = success
        else:
            print("[FOCUS INFO] Website blocking skipped: Server does not have Administrator privileges.")
            
    return get_focus_status()

def stop_focus_session() -> dict:
    """Stops the focus session and restores the hosts file to unblock websites."""
    if _focus_state["websites_blocked"]:
        _modify_hosts_block(block=False)
        
    _focus_state["is_active"] = False
    _focus_state["start_time"] = 0.0
    _focus_state["duration_seconds"] = 0
    _focus_state["end_time"] = 0.0
    _focus_state["websites_blocked"] = False
    _focus_state["has_admin"] = check_admin_privileges()
    
    return get_focus_status()

def _modify_hosts_block(block: bool) -> bool:
    """Helper to inject or remove website block entries inside hosts file using marker boundaries."""
    try:
        if not os.path.exists(HOSTS_PATH):
            return False
            
        # Read current content
        with open(HOSTS_PATH, "r", encoding="utf-8", errors="ignore") as f:
            lines = f.readlines()
            
        # Remove any existing Jarvis blocks
        new_lines = []
        in_block = False
        for line in lines:
            if line == MARKER_START:
                in_block = True
                continue
            if line == MARKER_END:
                in_block = False
                continue
            if not in_block:
                new_lines.append(line)
                
        # If we are blocking, append the new Jarvis block at the end
        if block:
            new_lines.append("\n" + MARKER_START)
            for site in DISTRACTING_SITES:
                new_lines.append(f"{REDIRECT_IP} {site}\n")
            new_lines.append(MARKER_END)
            
        # Write back changes (with admin rights)
        with open(HOSTS_PATH, "w", encoding="utf-8") as f:
            f.writelines(new_lines)
            
        print(f"[FOCUS SYSTEM] Hosts file successfully updated: Block={block}")
        return True
    except Exception as e:
        print(f"[FOCUS ERROR] Failed to modify hosts file: {e}")
        return False
