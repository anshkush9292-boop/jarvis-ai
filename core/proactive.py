"""
Proactive Contextual Assistance Engine for Jarvis.
Level 1: Fixed scheduled checks (meetings, reminders, battery, weather, breaks, system health, emails, news)
Level 2: Smart AI Context — Gemini analyzes conversations to find pending tasks/promises
"""
import os
import time
import json
import hashlib
import asyncio
import subprocess
import traceback
from datetime import datetime, timedelta
from typing import List, Dict, Optional

# ─── Notification Queue ───────────────────────────────────────────────
_notification_queue: List[Dict] = []
_dismissed_ids: set = set()
_cooldowns: Dict[str, float] = {}  # alert_type -> last_fired_timestamp
_last_interaction_time: float = time.time()
_morning_briefing_done: bool = False
_ai_suggestion_hashes: set = set()  # 24hr dedup for Level 2
_last_seen_email_id: Optional[str] = None
_last_seen_news_hash: Optional[str] = None

# Cooldown durations (seconds) per alert type
COOLDOWN_MAP = {
    "meeting": 300,        # 5 min — don't repeat same meeting alert
    "reminder": 120,       # 2 min
    "battery": 600,        # 10 min — don't nag about battery
    "weather": 1800,       # 30 min
    "break": 1800,         # 30 min
    "briefing": 43200,     # 12 hours — once per session
    "ai_context": 900,     # 15 min
    "system_health": 900,  # 15 min
    "email": 180,          # 3 min
    "news": 14400,         # 4 hours
}

BREAK_THRESHOLD_SECONDS = 7200  # 2 hours before suggesting break


def _generate_id() -> str:
    return f"notif_{int(time.time() * 1000)}"


def _is_on_cooldown(alert_type: str) -> bool:
    last = _cooldowns.get(alert_type, 0)
    cooldown = COOLDOWN_MAP.get(alert_type, 300)
    return (time.time() - last) < cooldown


def _mark_fired(alert_type: str):
    _cooldowns[alert_type] = time.time()


def update_interaction_time():
    """Call this whenever user sends a message or interacts."""
    global _last_interaction_time
    _last_interaction_time = time.time()


def add_notification(alert_type: str, message: str, priority: str = "normal", speak: bool = True):
    """Add a notification to the queue and auto-speak it if requested."""
    notif_id = _generate_id()
    notif = {
        "id": notif_id,
        "type": alert_type,
        "message": message,
        "priority": priority,
        "speak": speak,
        "timestamp": datetime.now().isoformat(),
        "dismissed": False
    }
    _notification_queue.append(notif)
    _mark_fired(alert_type)
    print(f"[PROACTIVE] Added notification: [{alert_type}] {message[:80]}...")
    return notif


def get_pending_notifications() -> List[Dict]:
    """Return all undismissed notifications."""
    return [n for n in _notification_queue if not n["dismissed"] and n["id"] not in _dismissed_ids]


def dismiss_notification(notif_id: str) -> bool:
    """Dismiss a notification by ID."""
    _dismissed_ids.add(notif_id)
    for n in _notification_queue:
        if n["id"] == notif_id:
            n["dismissed"] = True
            return True
    return False


def clear_old_notifications():
    """Remove notifications older than 1 hour to prevent memory leak."""
    global _notification_queue
    cutoff = (datetime.now() - timedelta(hours=1)).isoformat()
    _notification_queue = [n for n in _notification_queue if n["timestamp"] > cutoff]
    if len(_ai_suggestion_hashes) > 200:
        _ai_suggestion_hashes.clear()


# ═══════════════════════════════════════════════════════════════════════
# SYSTEM SPEC NATIVE UTILITIES (No psutil dependencies)
# ═══════════════════════════════════════════════════════════════════════

def _wmic_cpu() -> Optional[int]:
    try:
        out = subprocess.check_output(
            "wmic cpu get LoadPercentage",
            shell=True, timeout=5
        ).decode().strip()
        lines = [l.strip() for l in out.split('\n') if l.strip()]
        if len(lines) >= 2:
            return int(lines[1])
    except Exception:
        pass
    return None


def _wmic_ram() -> tuple:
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


# ═══════════════════════════════════════════════════════════════════════
# LEVEL 1: Fixed Scheduled Checks
# ═══════════════════════════════════════════════════════════════════════

def check_upcoming_meetings():
    """Check Google Calendar for meetings in the next 15 minutes."""
    if _is_on_cooldown("meeting"):
        return

    try:
        from core.google_services import get_google_credentials
        from googleapiclient.discovery import build

        creds = get_google_credentials(allow_interactive=False)
        if not creds:
            return

        service = build('calendar', 'v3', credentials=creds)
        now = datetime.utcnow()
        time_min = now.isoformat() + 'Z'
        time_max = (now + timedelta(minutes=15)).isoformat() + 'Z'

        events_result = service.events().list(
            calendarId='primary',
            timeMin=time_min,
            timeMax=time_max,
            maxResults=5,
            singleEvents=True,
            orderBy='startTime'
        ).execute()

        events = events_result.get('items', [])
        for event in events:
            start = event['start'].get('dateTime', event['start'].get('date'))
            summary = event.get('summary', 'Untitled Meeting')

            try:
                start_dt = datetime.fromisoformat(start.replace('Z', '+00:00'))
                now_aware = datetime.now(start_dt.tzinfo) if start_dt.tzinfo else datetime.now()
                diff = (start_dt - now_aware).total_seconds() / 60
                mins = max(1, int(diff))
            except Exception:
                mins = "kuch"

            add_notification(
                "meeting",
                f"Master, {mins} minute mein aapki meeting hai: '{summary}'. Kya notes prepare karoon?",
                priority="high",
                speak=True
            )
    except ImportError:
        pass
    except Exception as e:
        print(f"[PROACTIVE] Calendar check error: {e}")


def check_approaching_reminders():
    """Check for reminders that are due in the next 5 minutes."""
    if _is_on_cooldown("reminder"):
        return

    try:
        from core.reminders import load_reminders
        reminders = load_reminders()
        now = datetime.now()
        alert_window = now + timedelta(minutes=5)

        for r in reminders:
            if r.get("triggered", False):
                continue
            try:
                due = datetime.fromisoformat(r["due_time"])
                if now < due <= alert_window:
                    mins = max(1, int((due - now).total_seconds() / 60))
                    add_notification(
                        "reminder",
                        f"Master, {mins} minute mein aapka reminder due hai: '{r['text']}'",
                        priority="high",
                        speak=True
                    )
            except Exception:
                continue
    except Exception as e:
        print(f"[PROACTIVE] Reminder check error: {e}")


def check_battery_low():
    """Check battery level using native wmic with robust header mapping."""
    if _is_on_cooldown("battery"):
        return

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

            charge_str = data.get("EstimatedChargeRemaining", "100")
            charge = int(charge_str) if charge_str.isdigit() else 100

            status_str = data.get("BatteryStatus", "1")
            status_code = int(status_str) if status_str.isdigit() else 1
            is_charging = status_code in [2, 6, 7]

            # Trigger alert only when discharging and charge is low
            if charge <= 20 and not is_charging:
                add_notification(
                    "battery",
                    f"Master, battery sirf {charge}% bachi hai — charger laga lo!",
                    priority="high" if charge <= 10 else "normal",
                    speak=True
                )
    except Exception as e:
        print(f"[PROACTIVE] Battery check error: {e}")


def check_weather_alert():
    """Check weather and speak temperature/alerts."""
    if _is_on_cooldown("weather"):
        return

    try:
        import urllib.request
        url = "https://wttr.in/?format=%C+%t+%h+%w"
        req = urllib.request.Request(url, headers={"User-Agent": "Jarvis/3.1"})
        with urllib.request.urlopen(req, timeout=5) as resp:
            weather = resp.read().decode().strip()

        if not weather or "Unknown" in weather:
            return

        rain_keywords = ["rain", "drizzle", "shower", "storm", "thunder", "snow"]
        weather_lower = weather.lower()
        if any(k in weather_lower for k in rain_keywords):
            add_notification(
                "weather",
                f"Master, weather alert: {weather}. Bahaar jaane se pehle tayyari kar lo!",
                priority="normal",
                speak=True
            )
    except Exception as e:
        print(f"[PROACTIVE] Weather check error: {e}")


def check_work_break():
    """Suggest a break after 2 hours of continuous work."""
    if _is_on_cooldown("break"):
        return

    elapsed = time.time() - _last_interaction_time
    if elapsed < 300:  # User was active in last 5 min
        last_break = _cooldowns.get("break", 0)
        if last_break == 0:
            _mark_fired("break")
            return
        time_since_last_break = time.time() - last_break
        if time_since_last_break >= BREAK_THRESHOLD_SECONDS:
            add_notification(
                "break",
                "Master, 2 ghante se lagatar kaam kar rahe ho — 5 minute ka break le lo! Thoda stretch karo aur paani piyo.",
                priority="normal",
                speak=True
            )


def check_system_health():
    """Monitor CPU and RAM usage natively and alert if overloaded."""
    if _is_on_cooldown("system_health"):
        return

    try:
        cpu = _wmic_cpu()
        ram_pct, _ = _wmic_ram()

        if cpu and cpu >= 85:
            add_notification(
                "system_health",
                f"Master, CPU load {cpu}% tak chala gaya hai! Heavy apps close kar lo.",
                priority="high",
                speak=True
            )
        elif ram_pct and ram_pct >= 90:
            add_notification(
                "system_health",
                f"Master, memory usage {ram_pct}% hai. RAM release karne ke liye tab ya apps clear karo.",
                priority="normal",
                speak=True
            )
    except Exception as e:
        print(f"[PROACTIVE] System health check error: {e}")


def check_new_emails():
    """Monitor unread important emails via IMAP and alert instantly."""
    global _last_seen_email_id
    if _is_on_cooldown("email"):
        return

    try:
        email_addr = os.getenv("GMAIL_EMAIL", "").strip()
        app_pass = os.getenv("GMAIL_APP_PASSWORD", "").strip()
        if not email_addr or not app_pass:
            return

        import ssl
        import imaplib
        import email as email_module
        from core.email_brain import score_email, _decode_str, _extract_body_preview

        ctx = ssl.create_default_context()
        mail = imaplib.IMAP4_SSL("imap.gmail.com", 993, ssl_context=ctx)
        mail.login(email_addr, app_pass)
        mail.select("INBOX")

        status, messages = mail.search(None, "UNSEEN")
        if status != "OK" or not messages[0]:
            mail.logout()
            return

        email_ids = messages[0].split()
        if not email_ids:
            mail.logout()
            return

        latest_id = email_ids[-1].decode()
        if _last_seen_email_id is None:
            _last_seen_email_id = latest_id
            mail.logout()
            return

        if latest_id == _last_seen_email_id:
            mail.logout()
            return

        _last_seen_email_id = latest_id

        res, data = mail.fetch(latest_id.encode(), "(RFC822)")
        if res == "OK":
            raw_email = data[0][1]
            msg = email_module.message_from_bytes(raw_email)
            subject = _decode_str(msg.get("Subject"))
            sender = _decode_str(msg.get("From"))
            body = _extract_body_preview(msg)

            _, tier, _ = score_email(subject, sender, body)
            if tier == "important":
                clean_sender = sender.split("<")[0].strip().replace('"', '')
                add_notification(
                    "email",
                    f"Master, ek important email aayi hai {clean_sender} se. Subject hai: '{subject}'.",
                    priority="high",
                    speak=True
                )
        mail.logout()
    except Exception as e:
        print(f"[PROACTIVE EMAIL] Check failed: {e}")


def check_latest_news():
    """Poll breaking news of interest periodically."""
    global _last_seen_news_hash
    if _is_on_cooldown("news"):
        return

    try:
        from core.agent_tools import search_web
        res = search_web("latest tech and marketing breaking news")
        if res and "Title:" in res:
            first_block = res.split("---")[0]
            if "Title:" in first_block:
                title = first_block.split("Title:")[1].split("URL:")[0].strip()
                news_hash = hashlib.md5(title.lower().encode()).hexdigest()[:12]
                
                if _last_seen_news_hash is None:
                    _last_seen_news_hash = news_hash
                    return

                if news_hash == _last_seen_news_hash:
                    return

                _last_seen_news_hash = news_hash
                add_notification(
                    "news",
                    f"Master, abhi breaking news aayi hai: {title}.",
                    priority="normal",
                    speak=True
                )
    except Exception as e:
        print(f"[PROACTIVE NEWS] News poll failed: {e}")


def generate_morning_briefing():
    """Generate a smart morning greeting with day summary. Once per session."""
    global _morning_briefing_done
    if _morning_briefing_done or _is_on_cooldown("briefing"):
        return

    hour = datetime.now().hour
    if hour < 5 or hour > 11:
        _morning_briefing_done = True
        return

    parts = []
    greeting = "Good morning Master!"

    today = datetime.now().strftime("%A, %B %d, %Y")
    parts.append(f"Aaj {today} hai.")

    # Upcoming meetings count
    try:
        from core.google_services import get_google_credentials
        from googleapiclient.discovery import build
        creds = get_google_credentials(allow_interactive=False)
        if creds:
            service = build('calendar', 'v3', credentials=creds)
            now = datetime.utcnow()
            end_of_day = now.replace(hour=23, minute=59, second=59)
            events = service.events().list(
                calendarId='primary',
                timeMin=now.isoformat() + 'Z',
                timeMax=end_of_day.isoformat() + 'Z',
                singleEvents=True
            ).execute().get('items', [])
            if events:
                parts.append(f"Aaj {len(events)} meeting{'s' if len(events) > 1 else ''} hai.")
            else:
                parts.append("Aaj koi meeting nahi hai — free day!")
    except Exception:
        pass

    # Pending reminders
    try:
        from core.reminders import get_active_reminders
        active = get_active_reminders()
        if active:
            parts.append(f"{len(active)} pending reminder{'s' if len(active) > 1 else ''} hai.")
    except Exception:
        pass

    # Weather
    try:
        import urllib.request
        url = "https://wttr.in/?format=%C+%t"
        req = urllib.request.Request(url, headers={"User-Agent": "Jarvis/3.1"})
        with urllib.request.urlopen(req, timeout=5) as resp:
            weather = resp.read().decode().strip()
        if weather and "Unknown" not in weather:
            parts.append(f"Mausam: {weather}.")
    except Exception:
        pass

    if parts:
        message = f"{greeting} {' '.join(parts)}"
        add_notification(
            "briefing",
            message,
            priority="normal",
            speak=True
        )
    _morning_briefing_done = True


# ═══════════════════════════════════════════════════════════════════════
# LEVEL 2: Smart AI Context Analysis
# ═══════════════════════════════════════════════════════════════════════

async def smart_context_check():
    """
    Analyzes recent conversation history using Gemini to find
    pending tasks, promises, follow-ups, and important situations.
    """
    if _is_on_cooldown("ai_context"):
        return

    try:
        from memory.manager import load_short_term_history
        from core.quota_manager import is_in_cooldown as gemini_in_cooldown

        if gemini_in_cooldown():
            print("[PROACTIVE] Skipping AI context check — Gemini in cooldown")
            return

        history = load_short_term_history()
        if not history or len(history) < 3:
            return

        recent = history[-15:]
        context_text = "\n".join([
            f"[{m.get('role', '?')}] ({m.get('timestamp', '?')}): {m.get('message', '')[:200]}"
            for m in recent
        ])

        analysis_prompt = (
            "Tum ek smart AI assistant ho. Neeche recent conversations hain between a user (Master) "
            "aur assistant (Jarvis). Analyze karo aur batao:\n\n"
            "1. Kya koi PENDING TASK hai jo user ne mention kiya but complete nahi hua?\n"
            "2. Kya user ne koi PROMISE kiya (like 'baad mein karunga', 'kal bhejunga')?\n"
            "3. Kya koi IMPORTANT FOLLOW-UP hai (like unread email reply, deadline mention)?\n"
            "4. Kya koi CONCERN hai (like health, stress, deadline pressure)?\n\n"
            "RULES:\n"
            "- Sirf GENUINELY important cheezein mention karo\n"
            "- Casual conversations ignore karo\n"
            "- Already completed tasks ignore karo\n"
            "- Maximum 3 suggestions do\n"
            "- Format: [SUGGEST] <short reminder message in Hinglish>\n"
            "- Agar kuch important nahi hai toh sirf [NONE] likho\n\n"
            f"RECENT CONVERSATIONS:\n{context_text}"
        )

        import google.generativeai as genai
        from dotenv import load_dotenv
        load_dotenv()

        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            return

        genai.configure(api_key=api_key)
        model = genai.GenerativeModel("gemini-2.0-flash-lite")
        try:
            response = await model.generate_content_async(analysis_prompt)
        except Exception as e:
            if "429" in str(e) or "quota" in str(e).lower() or "ResourceExhausted" in str(type(e).__name__):
                print("[PROACTIVE] Rate limit hit, pausing for 10 minutes")
                import asyncio
                await asyncio.sleep(600)
                return
            raise

        if not response or not response.text:
            return

        result = response.text.strip()
        print(f"[PROACTIVE L2] AI Context Result: {result[:200]}")

        if "[NONE]" in result:
            _mark_fired("ai_context")
            return

        suggestions = []
        for line in result.split("\n"):
            line = line.strip()
            if "[SUGGEST]" in line:
                suggestion = line.split("[SUGGEST]")[-1].strip()
                if suggestion:
                    suggestions.append(suggestion)

        for suggestion in suggestions[:3]:
            suggestion_hash = hashlib.md5(suggestion.lower().encode()).hexdigest()[:12]
            if suggestion_hash in _ai_suggestion_hashes:
                continue
            _ai_suggestion_hashes.add(suggestion_hash)

            add_notification(
                "ai_context",
                suggestion,
                priority="normal",
                speak=True  # Speak AI context warnings too!
            )

        _mark_fired("ai_context")

    except Exception as e:
        print(f"[PROACTIVE L2] Smart context error: {e}")
        traceback.print_exc()


# ═══════════════════════════════════════════════════════════════════════
# MASTER CHECK FUNCTION
# ═══════════════════════════════════════════════════════════════════════

async def check_all():
    """Run all proactive checks."""
    clear_old_notifications()

    try:
        generate_morning_briefing()
    except Exception as e:
        print(f"[PROACTIVE] Briefing error: {e}")

    try:
        check_approaching_reminders()
    except Exception as e:
        print(f"[PROACTIVE] Reminder check error: {e}")

    try:
        check_battery_low()
    except Exception as e:
        print(f"[PROACTIVE] Battery check error: {e}")

    try:
        check_upcoming_meetings()
    except Exception as e:
        print(f"[PROACTIVE] Meeting check error: {e}")

    try:
        check_weather_alert()
    except Exception as e:
        print(f"[PROACTIVE] Weather check error: {e}")

    try:
        check_work_break()
    except Exception as e:
        print(f"[PROACTIVE] Break check error: {e}")

    try:
        check_system_health()
    except Exception as e:
        print(f"[PROACTIVE] System health check error: {e}")

    try:
        check_new_emails()
    except Exception as e:
        print(f"[PROACTIVE] Email check error: {e}")

    try:
        check_latest_news()
    except Exception as e:
        print(f"[PROACTIVE] News check error: {e}")

    # Level 2: Smart AI Context
    try:
        await smart_context_check()
    except Exception as e:
        print(f"[PROACTIVE L2] AI context error: {e}")


def get_settings() -> dict:
    """Current proactive settings."""
    return {
        "enabled": True,
        "level1_interval_sec": 60,
        "level2_interval_sec": 900,
        "cooldowns": {k: v for k, v in COOLDOWN_MAP.items()},
        "break_threshold_hours": BREAK_THRESHOLD_SECONDS / 3600,
        "morning_briefing_done": _morning_briefing_done,
        "pending_count": len(get_pending_notifications()),
    }
