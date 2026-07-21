"""
memory.py — Jarvis Conversation Memory System
===============================================
Ye module Jarvis ki conversation history ko local JSON file mein save karta hai.
Har session ke baad bhi Jarvis ko yaad rehta hai ki pehle kya baat hui thi.

Features:
- Chat history JSON file mein persist hoti hai
- Har message ka timestamp save hota hai
- Gemini ko last N messages context ke roop mein milte hain
- File corrupt hone par graceful recovery
"""

import json
import os
from datetime import datetime

# History file ka path (jarvis.py ke saath same folder mein)
HISTORY_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "chat_history.json")

# Maximum messages jo memory mein rakhni hain (purani delete ho jaayengi)
MAX_HISTORY = 100

# Maximum messages jo Gemini ko context mein bheji jaayengi
MAX_CONTEXT_MESSAGES = 30


def _get_timestamp():
    """Current timestamp readable format mein return karta hai."""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def load_history():
    """
    chat_history.json se puri conversation history load karta hai.
    Agar file nahi hai ya corrupt hai, toh empty list return karta hai.
    """
    if not os.path.exists(HISTORY_FILE):
        return []

    try:
        with open(HISTORY_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            # Validate ki data ek list hai
            if isinstance(data, list):
                return data
            else:
                print(f"  [WARN] Memory: chat_history.json ka format galat hai, reset kar raha hoon.")
                return []
    except json.JSONDecodeError:
        print(f"  [WARN] Memory: chat_history.json corrupt hai, reset kar raha hoon.")
        return []
    except Exception as e:
        print(f"  [ERROR] Memory: History load karne mein error: {e}")
        return []


def save_message(role, message):
    """
    Ek nayi message ko history mein add karta hai aur file mein save karta hai.
    
    Args:
        role (str): 'user' ya 'jarvis'
        message (str): Jo bola/likha gaya
    """
    history = load_history()

    # Naya entry banao
    entry = {
        "role": role,
        "message": message,
        "timestamp": _get_timestamp()
    }
    history.append(entry)

    # Agar history MAX_HISTORY se zyada ho gayi, purani entries hatao
    if len(history) > MAX_HISTORY:
        history = history[-MAX_HISTORY:]

    # File mein save karo
    try:
        with open(HISTORY_FILE, "w", encoding="utf-8") as f:
            json.dump(history, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"  [ERROR] Memory: History save karne mein error: {e}")


def get_context_for_gemini():
    """
    Gemini API ke liye conversation history ko format karta hai.
    Last MAX_CONTEXT_MESSAGES messages return karta hai
    google.generativeai ke chat format mein:
    [{"role": "user", "parts": ["..."]}, {"role": "model", "parts": ["..."]}]
    
    IMPORTANT: Gemini requires:
    - History MUST start with "user" role
    - Roles MUST alternate (user, model, user, model...)
    - "parts" MUST be a list of strings, NOT a plain string
    """
    try:
        history = load_history()
        if not history:
            return []

        # Sirf last N messages lo
        recent = history[-MAX_CONTEXT_MESSAGES:]

        # Gemini chat format mein convert karo (with proper alternation)
        gemini_history = []
        last_role = None

        for entry in recent:
            gemini_role = "user" if entry.get("role") == "user" else "model"
            message_text = entry.get("message", "").strip()

            # Skip empty messages
            if not message_text:
                continue

            # Skip consecutive same-role messages (Gemini doesn't allow)
            if gemini_role == last_role:
                # Merge with previous message instead of skipping
                if gemini_history:
                    gemini_history[-1]["parts"][0] += " " + message_text
                continue

            gemini_history.append({
                "role": gemini_role,
                "parts": [message_text]   # MUST be a list!
            })
            last_role = gemini_role

        # Gemini requires history to START with "user"
        # Remove leading "model" messages if any
        while gemini_history and gemini_history[0]["role"] == "model":
            gemini_history.pop(0)

        # Gemini requires history to END with "model" (not "user")
        # Remove trailing "user" messages if any
        while gemini_history and gemini_history[-1]["role"] == "user":
            gemini_history.pop()

        # If after cleanup we have nothing valid, return empty
        if len(gemini_history) < 2:
            return []

        print(f"  [LOG] Memory: {len(gemini_history)} messages formatted for Gemini context.")
        return gemini_history

    except Exception as e:
        print(f"  [ERROR] Memory: get_context_for_gemini failed: {type(e).__name__}: {e}")
        return []


def get_history_summary():
    """
    Memory ka short summary return karta hai (debugging/stats ke liye).
    """
    history = load_history()
    if not history:
        return "Koi purani conversation nahi hai. Fresh start!"

    total = len(history)
    user_msgs = sum(1 for h in history if h["role"] == "user")
    jarvis_msgs = sum(1 for h in history if h["role"] == "jarvis")

    # Pehli aur last message ka time
    first_time = history[0].get("timestamp", "unknown")
    last_time = history[-1].get("timestamp", "unknown")

    return (
        f"Total messages: {total} (User: {user_msgs}, Jarvis: {jarvis_msgs}). "
        f"Pehli baat: {first_time}, Last baat: {last_time}."
    )


def clear_history():
    """Puri history delete kar deta hai (fresh start ke liye)."""
    try:
        if os.path.exists(HISTORY_FILE):
            os.remove(HISTORY_FILE)
            print("  [LOG] Memory: History cleared successfully.")
    except Exception as e:
        print(f"  [ERROR] Memory: History clear karne mein error: {e}")
