import os
import re
import platform
import subprocess
from datetime import datetime


def _wmic_battery():
    """Returns battery % and charging status using native wmic. No psutil needed."""
    try:
        out = subprocess.check_output(
            "wmic path Win32_Battery get EstimatedChargeRemaining,BatteryStatus",
            shell=True, timeout=5
        ).decode().strip()
        lines = [l.strip() for l in out.split('\n') if l.strip()]
        if len(lines) >= 2:
            headers = lines[0].split()
            values = lines[1].split()
            data = dict(zip(headers, values))
            
            charge = data.get("EstimatedChargeRemaining", "?")
            status_code_str = data.get("BatteryStatus", "1")
            status_code = int(status_code_str) if status_code_str.isdigit() else 1
            charging = status_code in [2, 6, 7]
            return charge, charging
    except Exception:
        pass
    return None, None


def _wmic_ram():
    """Returns RAM used% and total GB using native wmic. No psutil needed."""
    try:
        out = subprocess.check_output(
            "wmic OS get FreePhysicalMemory,TotalVisibleMemorySize",
            shell=True, timeout=5
        ).decode().strip()
        lines = [l.strip() for l in out.split('\n') if l.strip()]
        if len(lines) >= 2:
            headers = lines[0].split()
            values = lines[1].split()
            d = dict(zip(headers, values))
            free = int(d.get('FreePhysicalMemory', 0))
            total = int(d.get('TotalVisibleMemorySize', 0))
            if total > 0:
                used_pct = round(((total - free) / total) * 100, 1)
                total_gb = round(total / 1024 / 1024, 1)
                return used_pct, total_gb
    except Exception:
        pass
    return None, None


def handle_system_commands(text_lower, raw_text):
    """
    Handles system time, date, screenshot, and specs.
    Uses native Windows wmic — no psutil dependency.
    Returns: response text if matched, None otherwise.
    """
    # 1. Current Time (strict: short queries only, not conversational sentences)
    if len(text_lower) < 60:
        if re.search(r'\b(time|samay|waqt|baja)\b', text_lower):
            if any(w in text_lower for w in ["batao", "btao", "kitna", "what", "kya"]):
                now = datetime.now().strftime("%I:%M %p")
                print(f"[COMMAND LOG] Executing system time query: {now}")
                return f"Abhi time ho raha hai {now}, bhai."

    # 2. Today's Date (strict: short queries only)
    if len(text_lower) < 60:
        if re.search(r'\b(date|tarikh|tareekh)\b', text_lower) or (re.search(r'\bday\b', text_lower) and re.search(r'\b(kya|kaun|which|today)\b', text_lower)):
            if any(w in text_lower for w in ["batao", "btao", "aaj", "today", "kya"]):
                today = datetime.now().strftime("%B %d, %Y (%A)")
                print(f"[COMMAND LOG] Executing system date query: {today}")
                return f"Aaj tarikh hai {today}."

    # 3. Screenshot
    if "screenshot" in text_lower:
        if any(w in text_lower for w in ["le", "lelo", "take", "capture"]):
            try:
                from PIL import ImageGrab
                desktop_path = os.path.join(os.environ.get("USERPROFILE", "C:\\"), "Desktop")
                filename = f"Jarvis_Screenshot_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
                filepath = os.path.join(desktop_path, filename)

                print(f"[COMMAND LOG] Taking screenshot, saving to: {filepath}")
                screenshot = ImageGrab.grab()
                screenshot.save(filepath)
                return f"Bhai, screenshot le liya hai aur Desktop pe save kar diya hai. File name hai: {filename}"
            except ImportError:
                return "Sorry bhai, screenshot lene ke liye 'Pillow' library installed nahi hai."
            except Exception as e:
                return f"Screenshot lene mein error aaya: {e}"

    # 4. System Info Specs
    if "system info" in text_lower or "specs" in text_lower or "specification" in text_lower:
        try:
            cpu = platform.processor()
            os_name = platform.system()
            os_rel = platform.release()
            print(f"[COMMAND LOG] Executing system specifications query.")
            return f"Bhai, tumhara OS hai: {os_name} {os_rel}, CPU architecture: {platform.machine()}. Processor: {cpu[:50]}..."
        except Exception as e:
            return f"System info fetch error: {e}"

    # 5. Battery and RAM — native wmic (no psutil!)
    if any(w in text_lower for w in ["battery", "charge", "ram", "memory", "status"]):
        if any(w in text_lower for w in ["kitni", "kitna", "batao", "status", "check", "kya"]):
            resp = "Bhai, system status yeh hai:\n"

            charge, charging = _wmic_battery()
            if charge is not None:
                plug_str = "plugged in" if charging else "battery par"
                resp += f"- Battery {charge}% charged hai aur laptop {plug_str} chal raha hai.\n"
            else:
                resp += "- Battery info nahi mila (Desktop PC ho sakta hai).\n"

            used_pct, total_gb = _wmic_ram()
            if used_pct is not None:
                resp += f"- RAM {used_pct}% use ho rahi hai (Total {total_gb} GB)."
            else:
                resp += "- RAM info check nahi ho paaya."

            print(f"[COMMAND LOG] Executing system status query (wmic native).")
            return resp.strip()

    return None
