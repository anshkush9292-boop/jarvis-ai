import os
import subprocess

def handle_files_commands(text_lower, raw_text):
    """
    Handles local files, applications, and folder commands using robust keyword matching.
    Returns: response text if matched, None otherwise.
    """
    user_profile = os.environ.get("USERPROFILE", "C:\\Users\\Default")

    # 1. Folders (Downloads, Desktop, Documents)
    if "download" in text_lower:
        if any(w in text_lower for w in ["kholo", "open", "show", "dikhao"]):
            path = os.path.join(user_profile, "Downloads")
            if os.path.exists(path):
                os.startfile(path)
                return "Downloads folder khol diya hai, bhai."
            return "Downloads folder nahi mila."

    if "desktop" in text_lower:
        if any(w in text_lower for w in ["kholo", "open", "show", "dikhao"]):
            path = os.path.join(user_profile, "Desktop")
            if os.path.exists(path):
                os.startfile(path)
                return "Desktop folder open kar diya hai."
            return "Desktop folder nahi mila."

    if "document" in text_lower:
        if any(w in text_lower for w in ["kholo", "open", "show", "dikhao"]):
            path = os.path.join(user_profile, "Documents")
            if os.path.exists(path):
                os.startfile(path)
                return "Documents folder khol diya hai."
            return "Documents folder nahi mila."

    # 2. System Apps
    # Notepad (robust keyword match for note pad, notepad, open note pad, etc.)
    if "notepad" in text_lower or ("note" in text_lower and "pad" in text_lower):
        if any(w in text_lower for w in ["kholo", "open", "chalao", "start", "run"]):
            try:
                print("[COMMAND LOG] Executing command: notepad.exe")
                subprocess.Popen("notepad.exe")
                return "Notepad khol diya hai, likhna shuru karo."
            except Exception as e:
                return f"Notepad kholne mein error aaya: {e}"

    # Calculator
    if "calc" in text_lower or "calculator" in text_lower or "calci" in text_lower:
        if any(w in text_lower for w in ["kholo", "open", "chalao", "start", "run"]):
            try:
                print("[COMMAND LOG] Executing command: calc.exe")
                subprocess.Popen("calc.exe")
                return "Calculator ready hai, bhai."
            except Exception as e:
                return f"Calculator kholne mein error aaya: {e}"

    # File Explorer
    if "explorer" in text_lower or ("file" in text_lower and "manager" in text_lower) or "my computer" in text_lower or "pc" in text_lower:
        if any(w in text_lower for w in ["kholo", "open", "show"]):
            try:
                print("[COMMAND LOG] Executing command: explorer.exe")
                subprocess.Popen("explorer.exe")
                return "File Explorer khol diya hai."
            except Exception as e:
                return f"File Explorer kholne mein error aaya: {e}"

    # Windows Settings
    if "setting" in text_lower or "control panel" in text_lower:
        if any(w in text_lower for w in ["kholo", "open", "show"]):
            try:
                print("[COMMAND LOG] Executing command: start ms-settings:")
                subprocess.Popen("start ms-settings:", shell=True)
                return "Windows Settings khol diya hai."
            except Exception as e:
                return f"Windows Settings kholne mein error aaya: {e}"

    # Command Prompt
    if "cmd" in text_lower or "terminal" in text_lower or "command prompt" in text_lower:
        if any(w in text_lower for w in ["kholo", "open", "run"]):
            try:
                print("[COMMAND LOG] Executing command: cmd.exe")
                subprocess.Popen("cmd.exe")
                return "Command Prompt khol diya hai."
            except Exception as e:
                return f"Command Prompt kholne mein error aaya: {e}"

    return None
