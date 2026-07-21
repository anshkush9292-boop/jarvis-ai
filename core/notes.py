import os
import json
import time
from datetime import datetime

NOTES_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "notes.json")

def load_notes():
    if not os.path.exists(NOTES_FILE):
        return []
    try:
        with open(NOTES_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        print(f"[NOTES] Error loading: {e}")
        return []

def save_notes(notes):
    try:
        with open(NOTES_FILE, "w", encoding="utf-8") as f:
            json.dump(notes, f, indent=4)
    except Exception as e:
        print(f"[NOTES] Error saving: {e}")

def add_note(text):
    notes = load_notes()
    note_id = str(int(time.time() * 1000))
    new_note = {
        "id": note_id,
        "text": text,
        "created_at": datetime.now().isoformat()
    }
    notes.append(new_note)
    save_notes(notes)
    print(f"[NOTES] Added note: '{text}'")
    return new_note

def get_all_notes():
    return load_notes()

def delete_note(note_id):
    notes = load_notes()
    initial_len = len(notes)
    notes = [n for n in notes if n.get("id") != note_id]
    if len(notes) < initial_len:
        save_notes(notes)
        return True
    return False

def clear_all_notes():
    save_notes([])
    return True
