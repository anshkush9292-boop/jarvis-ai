import os
import json
import sqlite3
import re
from datetime import datetime

# Define memory paths relative to project root
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHORT_TERM_FILE = os.path.join(BASE_DIR, "short_term_memory.json")
LONG_TERM_FILE = os.path.join(BASE_DIR, "long_term_memory.json")
PENDING_FILE = os.path.join(BASE_DIR, "pending_memory.json")
DB_FILE = os.path.join(BASE_DIR, "memory.db")

MAX_SHORT_TERM = 100
MAX_CONTEXT_MESSAGES = 10

def _get_timestamp():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

def init_db():
    """Initializes the SQLite FTS5 database for conversations."""
    try:
        conn = sqlite3.connect(DB_FILE)
        conn.execute("""
            CREATE VIRTUAL TABLE IF NOT EXISTS conversation_fts USING fts5(
                role,
                message,
                timestamp UNINDEXED
            );
        """)
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"[MEMORY ERROR] SQLite FTS5 init failed: {e}")

# =====================================================================
# SHORT TERM MEMORY MANAGER (Conversation History)
# =====================================================================
def load_short_term_history():
    if not os.path.exists(SHORT_TERM_FILE):
        return []
    try:
        with open(SHORT_TERM_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, list) else []
    except (json.JSONDecodeError, Exception):
        return []

def save_short_term_message(role, message):
    history = load_short_term_history()
    timestamp = _get_timestamp()
    entry = {
        "role": role,
        "message": message,
        "timestamp": timestamp
    }
    history.append(entry)
    if len(history) > MAX_SHORT_TERM:
        history = history[-MAX_SHORT_TERM:]
    try:
        with open(SHORT_TERM_FILE, "w", encoding="utf-8") as f:
            json.dump(history, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"[MEMORY ERROR] Short-term save fail: {e}")
        
    # Index in SQLite FTS5
    try:
        init_db()
        conn = sqlite3.connect(DB_FILE)
        conn.execute(
            "INSERT INTO conversation_fts(role, message, timestamp) VALUES (?, ?, ?)",
            (role, message, timestamp)
        )
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"[MEMORY ERROR] FTS5 indexing failed: {e}")

STOP_WORDS = {
    "hi", "hello", "hey", "kaise", "ho", "hai", "karo", "do", "kardo", "kya", "tha", "se", "ko", "aur", "ya",
    "h", "he", "is", "the", "a", "an", "and", "or", "to", "in", "of", "batao", "dikhao", "check", "please",
    "karna", "kr", "kra", "kru", "kar", "se", "par", "pe", "kyu", "kuch", "ke", "ki", "ka", "bhai", "yaar", 
    "ok", "nice", "yes", "no", "haan", "ha", "phir", "again", "tum", "main", "apne", "aap", "hu", "hoon",
    "tumko", "mai", "ase", "abhi", "chal", "chalao", "kardo", "kardeya"
}

def search_fts_memory(query: str, limit: int = 5) -> list:
    """
    Searches the SQLite FTS5 conversation database for relevant entries.
    Cleans the query, filters out stop words, and appends wildcard suffix matching.
    """
    init_db()
    try:
        # Extract alphanumeric words and filter out stop words
        raw_words = re.findall(r'\w+', query.lower())
        words = [w for w in raw_words if w not in STOP_WORDS and len(w) >= 3]
        
        # If no meaningful words left, skip search to avoid noise
        if not words:
            return []
            
        # Create FTS5 query with wildcard prefix matching for Hinglish/inflected terms
        fts_query = " AND ".join([f"{w}*" for w in words])
        
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute(
            "SELECT role, message, timestamp FROM conversation_fts WHERE message MATCH ? ORDER BY rank LIMIT ?",
            (fts_query, limit)
        )
        rows = cursor.fetchall()
        conn.close()
        
        return [{"role": r[0], "message": r[1], "timestamp": r[2]} for r in rows]
    except Exception as e:
        print(f"[MEMORY ERROR] FTS5 match query failed: {e}. Trying LIKE fallback...")
        try:
            # Simple keyword match without stop words if possible
            raw_words = re.findall(r'\w+', query.lower())
            words = [w for w in raw_words if w not in STOP_WORDS]
            search_term = words[0] if words else query
            
            conn = sqlite3.connect(DB_FILE)
            cursor = conn.cursor()
            cursor.execute(
                "SELECT role, message, timestamp FROM conversation_fts WHERE message LIKE ? LIMIT ?",
                (f"%{search_term}%", limit)
            )
            rows = cursor.fetchall()
            conn.close()
            return [{"role": r[0], "message": r[1], "timestamp": r[2]} for r in rows]
        except Exception:
            return []

def get_short_term_context():
    """
    Format messages specifically for Gemini API chat history context.
    Alternates user/model roles, starts with 'user', ends with 'model'.
    """
    try:
        history = load_short_term_history()
        if not history:
            return []

        recent = history[-MAX_CONTEXT_MESSAGES:]
        gemini_history = []
        last_role = None

        for entry in recent:
            gemini_role = "user" if entry.get("role") == "user" else "model"
            message_text = entry.get("message", "").strip()

            if not message_text:
                continue

            if gemini_role == last_role:
                if gemini_history:
                    gemini_history[-1]["parts"][0] += " " + message_text
                continue

            gemini_history.append({
                "role": gemini_role,
                "parts": [message_text]
            })
            last_role = gemini_role

        while gemini_history and gemini_history[0]["role"] == "model":
            gemini_history.pop(0)

        while gemini_history and gemini_history[-1]["role"] == "user":
            gemini_history.pop()

        if len(gemini_history) < 2:
            return []

        return gemini_history
    except Exception as e:
        print(f"[MEMORY ERROR] Context formatting failed: {e}")
        return []

def clear_short_term_history():
    try:
        if os.path.exists(SHORT_TERM_FILE):
            os.remove(SHORT_TERM_FILE)
            print("[MEMORY LOG] Short-term history cleared.")
    except Exception as e:
        print(f"[MEMORY ERROR] Short-term clear fail: {e}")


# =====================================================================
# LONG TERM MEMORY MANAGER (User Facts, Slang, Projects, Goals)
# =====================================================================
def load_long_term_memory():
    if not os.path.exists(LONG_TERM_FILE):
        return {
            "user_facts": {
                "name": "",
                "preferences": {},
                "slang_used": [],
                "learned_rules": []
            },
            "projects": [],
            "goals": [],
            "last_updated": _get_timestamp()
        }
    try:
        with open(LONG_TERM_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, dict) else {}
    except (json.JSONDecodeError, Exception):
        return {}

def save_long_term_memory(data):
    try:
        data["last_updated"] = _get_timestamp()
        with open(LONG_TERM_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"[MEMORY ERROR] Long-term save fail: {e}")

def update_long_term_fact(category, key, value):
    data = load_long_term_memory()
    if category not in data:
        data[category] = {}
    
    if isinstance(data[category], dict):
        data[category][key] = value
    elif isinstance(data[category], list):
        if value not in data[category]:
            data[category].append(value)
            
    save_long_term_memory(data)


# =====================================================================
# MEMORY REVIEW LAYER (Pending Memories)
# =====================================================================
def load_pending_memory():
    if not os.path.exists(PENDING_FILE):
        return {"active_pending": None}
    try:
        with open(PENDING_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, dict) else {"active_pending": None}
    except (json.JSONDecodeError, Exception):
        return {"active_pending": None}

def save_pending_memory(data):
    try:
        with open(PENDING_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"[MEMORY ERROR] Pending save fail: {e}")

def get_active_pending():
    data = load_pending_memory()
    return data.get("active_pending")

def set_active_pending(category, key, value):
    data = {
        "active_pending": {
            "category": category,
            "key": key,
            "value": value,
            "timestamp": _get_timestamp()
        }
    }
    save_pending_memory(data)
    print(f"[MEMORY LOG] Active pending fact set: {key} = {value}")

def clear_active_pending():
    save_pending_memory({"active_pending": None})
    print("[MEMORY LOG] Active pending fact cleared.")

def promote_active_pending():
    fact = get_active_pending()
    if not fact:
        return False
    
    category = fact.get("category", "user_facts")
    key = fact.get("key")
    value = fact.get("value")
    
    print(f"[MEMORY LOG] Promoting pending fact to long-term: {key} = {value} under {category}")
    update_long_term_fact(category, key, value)
    clear_active_pending()
    return True
