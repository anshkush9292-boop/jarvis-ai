import os
import json
import time
from datetime import datetime, timedelta

REMINDERS_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "reminders.json")

def load_reminders():
    if not os.path.exists(REMINDERS_FILE):
        return []
    try:
        with open(REMINDERS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        print(f"[REMINDERS] Error loading: {e}")
        return []

def save_reminders(reminders):
    try:
        with open(REMINDERS_FILE, "w", encoding="utf-8") as f:
            json.dump(reminders, f, indent=4)
    except Exception as e:
        print(f"[REMINDERS] Error saving: {e}")

def add_reminder(text, due_time):
    """
    Adds a reminder.
    due_time: datetime object or ISO string.
    """
    if isinstance(due_time, str):
        try:
            # Try to parse standard ISO format
            due_time_dt = datetime.fromisoformat(due_time.replace("Z", "+00:00"))
        except ValueError:
            print(f"[REMINDERS] Invalid due_time string: {due_time}")
            return None
    else:
        due_time_dt = due_time
        
    reminders = load_reminders()
    reminder_id = str(int(time.time() * 1000))
    new_reminder = {
        "id": reminder_id,
        "text": text,
        "due_time": due_time_dt.isoformat(),
        "created_at": datetime.now().isoformat(),
        "triggered": False
    }
    reminders.append(new_reminder)
    save_reminders(reminders)
    print(f"[REMINDERS] Added: '{text}' due at {due_time_dt}")
    return new_reminder

def add_relative_reminder(text, minutes=0, hours=0, seconds=0):
    due = datetime.now() + timedelta(minutes=minutes, hours=hours, seconds=seconds)
    return add_reminder(text, due)

def get_due_reminders():
    """
    Checks for due reminders, marks them as triggered, and returns them.
    """
    reminders = load_reminders()
    now_str = datetime.now().isoformat()
    due = []
    updated = False
    
    for r in reminders:
        if not r.get("triggered", False) and r.get("due_time") <= now_str:
            r["triggered"] = True
            due.append(r)
            updated = True
            
    if updated:
        save_reminders(reminders)
        
    return due

def get_active_reminders():
    """
    Returns list of all upcoming/non-triggered reminders.
    """
    reminders = load_reminders()
    now_str = datetime.now().isoformat()
    return [r for r in reminders if not r.get("triggered", False) and r.get("due_time") > now_str]

def delete_reminder(reminder_id):
    reminders = load_reminders()
    initial_len = len(reminders)
    reminders = [r for r in reminders if r.get("id") != reminder_id]
    if len(reminders) < initial_len:
        save_reminders(reminders)
        return True
    return False
