import os
import traceback
from datetime import datetime

# Centralized storage for the last error message
LAST_ERROR = "No errors logged yet in this session."
LOG_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "error.log")

def handle_error(exception, context_message="An error occurred"):
    """
    Centralized error handler. Logs detailed traceback to error.log
    and updates the active session error info.
    Returns a user-friendly Hinglish response message.
    """
    global LAST_ERROR
    tb = traceback.format_exc()
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    # Construct complete diagnostic error block
    LAST_ERROR = (
        f"Timestamp: {timestamp}\n"
        f"Context:   {context_message}\n"
        f"Exception: {type(exception).__name__}: {exception}\n"
        f"Traceback:\n{tb}"
    )
    
    # Log details to file quietly
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(f"\n==================== ERROR LOG ====================\n")
            f.write(LAST_ERROR)
            f.write(f"\n====================================================\n")
    except Exception as io_err:
        print(f"[ERROR HANDLER] Could not write to error.log: {io_err}")

    # Determine user-friendly Hinglish responses
    ex_name = type(exception).__name__
    err_str = str(exception).lower()
    if "ResourceExhausted" in ex_name or (hasattr(exception, 'code') and exception.code == 429) or "429" in err_str or "quota" in err_str:
        return "Master, Gemini ki daily limit khatam ho gayi hai — par main abhi bhi email aur system commands locally kar sakta hoon. Thodi der baad Gemini wapas try karenge."
    elif "ConnectionError" in ex_name or "Network" in ex_name or "timeout" in err_str or "unreachable" in err_str:
        return "Master, network connect nahi ho pa raha. Internet check karein — tab tak local commands chal jayengi."
    elif "APIKeyError" in ex_name or "invalid api key" in err_str:
        return "Master, GEMINI_API_KEY invalid lag rahi hai. .env file check karein."
    
    return "Master, ek chhota technical issue aaya. Main logs check kar raha hoon — local commands abhi bhi try kar sakte hain."

def get_last_error():
    global LAST_ERROR
    return LAST_ERROR
