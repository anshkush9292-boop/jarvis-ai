import os
import re
import subprocess
import random
import urllib.request
from datetime import datetime, date
from commands import handle_command
from core.nlp_processor import enhance_query


# =====================================================================
# LOCAL HELPER: Check emails directly using stored env credentials
# Works 100% offline from Gemini — uses IMAP directly
# =====================================================================
def _fetch_emails_locally(count=5, important_only=True, unread_only=False):
    """Fetches and triages emails — important only by default."""
    try:
        from core.email_brain import fetch_and_triage_emails
        return fetch_and_triage_emails(count=max(count, 15), important_only=important_only, unread_only=unread_only)
    except Exception as e:
        print(f"[LOCAL EMAIL ERROR] {e}")
        return None


# =====================================================================
# LOCAL HELPER: Outlook Calendar — native win32com, no extra API needed
# =====================================================================
def _get_google_calendar_meetings(check_tomorrow=False):
    """
    Fetches today's or tomorrow's meetings from Google Calendar.
    Returns a formatted string, or None on failure.
    """
    try:
        from core.google_services import get_calendar_events, is_google_authorized
        import datetime
        
        tz_ist = datetime.timezone(datetime.timedelta(hours=5, minutes=30))
        now = datetime.datetime.now(tz_ist)
        
        if check_tomorrow:
            target_day = now + datetime.timedelta(days=1)
            day_label = "kal (tomorrow)"
        else:
            target_day = now
            day_label = "aaj (today)"
            
        start_time = target_day.replace(hour=0, minute=0, second=0, microsecond=0).isoformat()
        end_time = target_day.replace(hour=23, minute=59, second=59, microsecond=999999).isoformat()
        
        events = get_calendar_events(start_time, end_time)
        if events is None:
            if not is_google_authorized():
                return "Master, Google account authorized nahi hai. Maine authorization ke liye background flow trigger kar diya hai, please check your browser tab and login."
            return f"Master, Google Calendar se {day_label} ke events fetch nahi ho paaye. Ek baar connectivity check kar lijiye."
            
        if not events:
            return f"Master, {day_label} aapka Google Calendar bilkul free hai! Koi meeting schedule nahi hai."
            
        formatted = []
        for event in events:
            summary = event.get('summary', '(No Title)')
            start = event.get('start', {}).get('dateTime') or event.get('start', {}).get('date', '')
            time_part = ""
            if 'T' in start:
                time_str = start.split('T')[1][:5]
                time_part = f"[{time_str}] "
            formatted.append(f"  • {time_part}{summary}")
            
        count = len(formatted)
        lines = [f"Master, {day_label} aapke paas {count} meeting(s) hain Google Calendar mein:"]
        lines.extend(formatted)
        return "\n".join(lines)
    except Exception as e:
        print(f"[GOOGLE CALENDAR ERROR] {e}")
        return "Master, Google Calendar fetch nahi ho paaya. Ek baar login credentials check kar lijiye."



# =====================================================================
# LOCAL HELPER: Morning Briefing — works offline, no Gemini needed
# =====================================================================
MOTIVATION_QUOTES = [
    "Ek kaam aaj pakka karo — aur wo karo jo kal ka tum shukriya adaa kare.",
    "Har subah ek nayi shuruat hai, Master. Aaj ka din aapka hai.",
    "Jo log successful hain, wo rozana wahi karte hain jo unsuccessful log kabhi nahi karte.",
    "Shuru karna hi sabse bada kadam hota hai.",
    "Aaj mehnat karo, taki kal ki kahani mein aap hero ho.",
    "Mushkilein aati hain taaki hum aur mazboot banen.",
    "Sapne wo nahi jo neend mein aaye, sapne wo hain jo neend na aane den.",
    "Energy follow karo, aur goals apne aap follow karenge.",
    "Chhote-chhote qadam bhi manzil tak pahunchate hain — rukna mat.",
]

def _get_weather_text():
    """Fetches clean current weather from wttr.in."""
    try:
        url = "https://wttr.in?format=%C+%t"
        req = urllib.request.Request(url, headers={"User-Agent": "curl/7.79.1"})
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.read().decode("utf-8").strip()
    except Exception:
        return None

def _get_morning_briefing():
    """Compiles a full morning briefing: date/time, weather, emails, quote."""
    now      = datetime.now()
    time_str = now.strftime("%I:%M %p")
    date_str = now.strftime("%A, %B %d %Y")

    lines = [
        f"Good morning Master! Aaj {date_str} hai aur time hai {time_str}.",
    ]

    # Weather
    weather = _get_weather_text()
    if weather:
        lines.append(f"Aaj ka mausam: {weather}. Bahaar nikalne se pehle check zaroor karo.")
    else:
        lines.append("Weather abhi fetch nahi ho paaya — shayad internet slow hai.")

    # Google Calendar
    meetings = _get_google_calendar_meetings()
    if meetings:
        lines.append(f"\n{meetings}")
    else:
        lines.append("\nGoogle Calendar accessible nahi hai — token.json checked?")

    # Emails
    email_report = _fetch_emails_locally(count=3)
    if email_report:
        lines.append("\nAapke latest teen emails:")
        lines.append(email_report)
    else:
        lines.append("\nEmails abhi fetch nahi ho paaye — credentials check karein ya baad mein try karein.")

    # Quote
    quote = random.choice(MOTIVATION_QUOTES)
    lines.append(f"\nAaj ka thought: {quote}")
    lines.append("\nBaaki sab ready hai Master — aaj bhi shandaar din hoga!")

    return "\n".join(lines)


# =====================================================================
# LOCAL HELPER: System Diagnostics
# =====================================================================
def _get_system_diagnostics():
    """Returns CPU, RAM, and Battery info natively using Windows commands."""
    info = {}

    # CPU
    try:
        out = subprocess.check_output("wmic cpu get loadpercentage", shell=True, timeout=5).decode().strip()
        match = re.search(r'\d+', out)
        info['cpu'] = f"{match.group()}%" if match else "unknown"
    except Exception:
        info['cpu'] = "check nahi ho paaya"

    # RAM
    try:
        out = subprocess.check_output("wmic OS get FreePhysicalMemory,TotalVisibleMemorySize", shell=True, timeout=5).decode().strip()
        lines_out = [l.strip() for l in out.split('\n') if l.strip()]
        if len(lines_out) >= 2:
            headers = lines_out[0].split()
            values  = lines_out[1].split()
            d = dict(zip(headers, values))
            free  = int(d.get('FreePhysicalMemory', 0))
            total = int(d.get('TotalVisibleMemorySize', 0))
            if total > 0:
                used_pct = int(((total - free) / total) * 100)
                total_gb = round(total / 1024 / 1024, 1)
                free_gb  = round(free  / 1024 / 1024, 1)
                info['ram'] = f"{used_pct}% use ho rahi hai (Total {total_gb}GB mein se {free_gb}GB free hai)"
            else:
                info['ram'] = "check nahi ho paaya"
        else:
            info['ram'] = "check nahi ho paaya"
    except Exception:
        info['ram'] = "check nahi ho paaya"

    # Battery
    try:
        out = subprocess.check_output("wmic path Win32_Battery get EstimatedChargeRemaining,BatteryStatus", shell=True, timeout=5).decode().strip()
        lines_out = [l.strip() for l in out.split('\n') if l.strip()]
        if len(lines_out) >= 2:
            parts = lines_out[1].split()
            charge = parts[0] if parts else "unknown"
            status_code = int(parts[1]) if len(parts) > 1 else 1
            status = "Charging" if status_code in [2, 6, 7] else "Discharging"
            info['battery'] = f"{charge}% ({status})"
        else:
            info['battery'] = "Desktop PC ya battery data nahi mila"
    except Exception:
        info['battery'] = "check nahi ho paaya"

    return (
        f"Master, aapke PC ki current health report:\n"
        f"- CPU Load: {info['cpu']}\n"
        f"- RAM: {info['ram']}\n"
        f"- Battery: {info['battery']}"
    )


# =====================================================================
# LOCAL HELPER: YouTube Direct Watch URL Extractor & Player
# =====================================================================
async def get_first_youtube_url(song_name):
    """
    Searches YouTube Music and returns the direct watch URL of the first video result.
    """
    import urllib.parse
    import httpx
    import re
    query = urllib.parse.quote(song_name)
    search_url = f"https://music.youtube.com/search?q={query}"
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(search_url, headers=headers, timeout=6.0)
            video_ids = re.findall(r'"videoId":"([a-zA-Z0-9_-]{11})"', response.text)
            if video_ids:
                return f"https://music.youtube.com/watch?v={video_ids[0]}"
    except Exception as e:
        print(f"[YOUTUBE ERROR] {e}")
    return None

async def play_youtube_song(song_name):
    """
    Finds direct YouTube watch URL and opens it in default browser.
    Returns (True, url) on success, (False, None) on failure.
    """
    import webbrowser
    url = await get_first_youtube_url(song_name)
    if url:
        try:
            webbrowser.open(url)
            print(f"[YOUTUBE SUCCESS] Playing direct URL: {url}")
            return True, url
        except Exception as e:
            print(f"[YOUTUBE OPEN ERROR] {e}")
            return False, None
    return False, None


# =====================================================================
# MAIN ROUTER
# =====================================================================

async def route_intent(prompt):

    """
    Routes the query to a local system command or to the Gemini AI engine.
    
    Args:
        prompt (str): User query
        
    Returns:
        tuple: (route_type, result_or_prompt)
               route_type: 'command' or 'ai'
    """
    if not prompt:
        return 'ai', prompt

    prompt = enhance_query(prompt)
    text_lower = prompt.lower().strip()
    # 1. TIME COMMANDS OVERRIDE
    time_phrases = ["time kya hua", "time batao", "what is the time", "samay kya hua", "samay batao", "waqt kya hua", "time kya hai", "time please"]
    is_time_request = any(p in text_lower for p in time_phrases) or (text_lower in ["time", "samay", "waqt", "time?", "what time is it"])
    if is_time_request:
        now = datetime.now().strftime("%I:%M %p")
        print(f"[COMMAND EXECUTED] System Time Override: {now}")
        return 'command', f"Abhi time ho raha hai {now}, Master."
        
    # 2. DATE COMMANDS OVERRIDE
    date_phrases = ["date kya hai", "date batao", "tarikh kya hai", "tarikh batao", "tareekh kya hai", "what is the date", "what is the day", "aaj kya date hai", "aaj kaun sa din hai", "aaj kya din hai"]
    is_date_request = any(p in text_lower for p in date_phrases) or (text_lower in ["date", "tarikh", "tareekh", "date?", "today's date", "aaj ki date"])
    if is_date_request:
        today = datetime.now().strftime("%B %d, %Y (%A)")
        print(f"[COMMAND EXECUTED] System Date Override: {today}")
        return 'command', f"Aaj date hai {today}, Master."

    # 2.5 WEATHER OVERRIDE (Offline-proof weather check)
    weather_phrases = ["weather kya hai", "mausam kaisa hai", "aaj ka mausam", "what is the weather", "weather report", "temperature kya hai", "aaj temperature kitna hai", "weather please", "temperature kitna hai", "weather kaisa hai"]
    is_weather_request = any(p in text_lower for p in weather_phrases) or (text_lower in ["weather", "mausam", "temperature", "weather?"])
    if is_weather_request:
        print("[COMMAND EXECUTED] System Weather Override")
        w = _get_weather_text()
        if w:
            return 'command', f"Master, aaj ka mausam hai: {w}. Bahaar nikalne se pehle dekh lijiye."
        else:
            return 'command', "Master, internet slow lag raha hai, isiliye current weather fetch nahi ho paaya."

    # 2.8 GIT AUTOMATION LOCAL INTERCEPT
    if "git commit" in text_lower or "commit all" in text_lower or "changes commit" in text_lower or (("commit" in text_lower or "push" in text_lower) and any(w in text_lower for w in ["karo", "kar do", "kardo", "run", "origin", "remote"])):
        print("[COMMAND EXECUTED] Git Commit Intercept triggered")
        from core.agent_tools import git_commit_all
        # Extract custom message if in quotes
        message = None
        match = re.search(r'["\'](._?)["\']', prompt)
        if match:
            message = match.group(1)
        res = git_commit_all(message)
        return 'command', res

    if "git status" in text_lower or ("status" in text_lower and "git" in text_lower):
        print("[COMMAND EXECUTED] Git Status Intercept triggered")
        from core.agent_tools import git_status
        res = git_status()
        return 'command', res

    # 3. EMAIL CHECK — LOCAL INTERCEPT (works even without Gemini API)
    email_triggers = [
        "check email", "check mail", "check my email", "check my mail",
        "latest email", "latest mail", "show email", "show mail",
        "inbox", "inbox dekho", "inbox dikhao", "email batao",
        "mail batao", "mera email", "meri mail", "aaj ka email",
        "emails batao", "mails batao", "email check karo", "mail check karo",
        "important mail", "important email", "new email", "new mail",
        "email check", "mail check", "email dekho", "mail dekho",
        "gmail check", "gmail dekho", "gmail batao", "gmail open",
        "koi mail", "koi email", "mail aayi", "email aayi",
        "mail dikhao", "email dikhao", "meri emails", "mera mail",
        "aaj ki mail", "aaj ki email", "unread mail", "unread email",
        "email padho", "mail padho", "email sunao", "mail sunao",
    ]
    if any(t in text_lower for t in email_triggers):
        print("[COMMAND EXECUTED] Local Email Intercept triggered")
        all_mail_triggers = [
            "sabhi mail", "saari mail", "all email", "all mail", "sab email",
            "poori mail", "har mail", "every email", "saari emails", "sabhi emails"
        ]
        important_only = not any(t in text_lower for t in all_mail_triggers)
        unread_only = any(t in text_lower for t in ["unread", "nayi", "nayan", "new", "unseen"])
        result = _fetch_emails_locally(count=5, important_only=important_only, unread_only=unread_only)
        if result:
            return 'command', result
        # If local fetch failed (no credentials), let AI handle with proper error context
        return 'ai', prompt

    # 3.5 GOOGLE CALENDAR — meetings check
    calendar_triggers = [
        "meetings", "meeting", "meating", "schedule", "schedual", "calendar", "calender",
        "appointment", "appointments"
    ]
    if any(t in text_lower for t in calendar_triggers):
        print("[COMMAND EXECUTED] Google Calendar triggered")
        tomorrow_words = ["tomorrow", "kal", "next day", "agle din"]
        check_tomorrow = any(w in text_lower for w in tomorrow_words)
        result = _get_google_calendar_meetings(check_tomorrow=check_tomorrow)
        if result:
            return 'command', result
        return 'command', "Master, Google Calendar se meetings nahi mil paaye. client_secret JSON root folder mein hai?"

    # 4. MORNING BRIEFING / DAILY DIGEST
    briefing_triggers = [
        "good morning", "good morning jarvis", "subah ka briefing",
        "morning briefing", "aaj ka briefing", "briefing do", "briefing batao",
        "digest batao", "aaj ka digest", "daily briefing", "morning digest",
        "aaj ka din kaisa hai", "din ki shuruat", "start my day"
    ]
    if any(t in text_lower for t in briefing_triggers):
        print("[COMMAND EXECUTED] Morning Briefing triggered")
        briefing = _get_morning_briefing()
        return 'command', briefing

    # 5. SYSTEM DIAGNOSTICS
    diag_triggers = [
        "check system", "system status", "pc status", "laptop status",
        "diagnostics", "system check", "pc check", "laptop check",
        "cpu usage", "ram usage", "battery status", "battery check",
        "check battery", "check cpu", "check ram", "system info",
        "pc health", "laptop health", "system health"
    ]
    if any(t in text_lower for t in diag_triggers):
        print("[COMMAND EXECUTED] System Diagnostics triggered")
        diag = _get_system_diagnostics()
        return 'command', diag

    # 5.4 WEBCAM / CAMERA DIAGNOSTIC (hardware — not used by Jarvis vision)
    camera_triggers = [
        "webcam check", "camera check", "camera test", "webcam test",
        "camera kharab", "webcam kharab", "camera problem", "webcam problem",
        "camera kaam nahi", "webcam kaam nahi", "camera fix", "webcam fix",
        "camera status", "webcam status", "mera camera", "mera webcam",
    ]
    if any(t in text_lower for t in camera_triggers):
        print("[COMMAND EXECUTED] Webcam Diagnostic triggered")
        try:
            from core.camera_diagnostic import format_diagnostic_report
            return 'command', format_diagnostic_report()
        except Exception as e:
            return 'command', f"Master, camera diagnostic run nahi ho paaya: {e}"

    # 5.5 QUICK NOTES LISTING
    notes_triggers = [
        "show my notes", "meri notes dikhao", "notes dikhao", "read my notes",
        "saved notes", "notes check", "notes list"
    ]
    if any(t in text_lower for t in notes_triggers):
        print("[COMMAND EXECUTED] Local Notes List triggered")
        try:
            from core.notes import get_all_notes
            notes = get_all_notes()
            if not notes:
                return 'command', "Master, aapke paas koi saved notes nahi hain."
            lines = ["Master, aapke saved notes yeh rahe:"]
            for i, n in enumerate(notes):
                lines.append(f"  • {n.get('text')}")
            return 'command', "\n".join(lines)
        except Exception as e:
            return 'command', f"Notes read karne mein error aaya: {e}"

    # 5.6 REMINDERS LISTING
    reminders_triggers = [
        "show my reminders", "reminders dekho", "aaj ke reminders", "mere reminders dikhao",
        "reminders check", "reminders list", "active reminders", "reminders dikhao"
    ]
    if any(t in text_lower for t in reminders_triggers):
        print("[COMMAND EXECUTED] Local Reminders List triggered")
        try:
            from core.reminders import get_active_reminders
            reminders = get_active_reminders()
            if not reminders:
                return 'command', "Master, aapka koi upcoming active reminder nahi hai."
            lines = ["Master, aapke active reminders yeh rahe:"]
            for i, r in enumerate(reminders):
                lines.append(f"  • {r.get('text')} (due at {r.get('due_time')})")
            return 'command', "\n".join(lines)
        except Exception as e:
            return 'command', f"Reminders read karne mein error aaya: {e}"



    # 6A. YOUTUBE DIRECT WATCH URL & PLAY (must come BEFORE media shortcuts)
    is_youtube_request = False
    extracted_song = None

    generic_song_triggers = [
        "koi gaana bajao", "koi gana bajao", "play song", "play a song", "play music",
        "gana bajao", "gaana bajao", "music chalao", "gaana chalao", "gana chalao",
        "koi bhi gana", "koi bhi gaana", "song play karo", "gaana play karo",
        "gana play karo", "music play karo", "koi gana chalao", "koi gaana chalao"
    ]

    youtube_patterns = [
        r"(?:play|bajao|chalao|suno)\s+(.+?)\s+(?:on|pe|par|in)\s+(?:youtube|you tube)",
        r"(?:youtube|you tube)\s+(?:pe|par|on|mein)\s+(.+?)\s+(?:play|bajao|chalao|suno|laga)",
        r"(?:youtube|you tube)\s+(?:pe|par|on|mein)\s+(.+?)$",
        r"(?:play|bajao|chalao|suno)\s+(.+?)\s+(?:youtube|you tube)",
        r"(.+?)\s+(?:bajao|chalao|laga)\s+(?:on|pe|par|in)\s+(?:youtube|you tube)",
        r"(.+?)\s+(?:bajao|chalao|laga)",
    ]

    if any(t in text_lower for t in generic_song_triggers):
        is_youtube_request = True
        extracted_song = "trending hindi songs"
    else:
        for pattern in youtube_patterns:
            match = re.search(pattern, text_lower)
            if match:
                candidate = match.group(1).strip()
                if candidate and candidate not in ["youtube", "you tube", "song", "gaana", "gana", "music", "play"]:
                    extracted_song = candidate
                    is_youtube_request = True
                    break

    if not is_youtube_request and ("youtube" in text_lower or "you tube" in text_lower):
        if any(word in text_lower for word in ["play", "bajao", "chalao", "suno", "laga", "song", "gaana", "gana", "music"]):
            is_youtube_request = True
            temp = text_lower
            for rw in ["play", "bajao", "chalao", "suno", "laga", "on", "pe", "par", "in", "mein", "youtube", "you tube", "song", "gaana", "gana", "music", "a", "the", "some"]:
                temp = temp.replace(rw, " ")
            extracted_song = " ".join(temp.split()).strip() or "trending hindi songs"

    if is_youtube_request:
        song_to_play = extracted_song if (extracted_song and len(extracted_song) > 1) else "trending hindi songs"
        print(f"[COMMAND EXECUTED] Searching YouTube direct watch URL for: '{song_to_play}'")
        success, url = await play_youtube_song(song_to_play)
        if success:
            display_name = song_to_play.title() if song_to_play != "trending hindi songs" else "gaana"
            return 'command', f"Master, {display_name} YouTube pe open kar diya hai. Enjoy!"

        else:
            return 'command', "Master, song dhundh nahi paya. Koi aur gaana batao."

    # 6B. SYSTEM & MEDIA OVERRIDES (Strict OS control shortcuts — NO song play overlap)
    from core.agent_tools import control_system_os
    
    media_shortcuts = {
        "volume_up":        ["volume up", "volume badhao", "awaz badhao", "increase volume", "volume tez"],
        "volume_down":      ["volume down", "volume kam", "awaz kam", "decrease volume", "volume dheeme"],
        "volume_mute":      ["mute", "unmute", "mute karo", "unmute karo", "awaz band"],
        "media_play_pause": ["pause", "pause karo", "resume", "media pause", "resume music", "play pause"],
        "media_next":       ["next", "next song", "agla gaana", "change song", "song change"],
        "media_prev":       ["previous", "prev", "pichla gaana", "previous song"],
        "lock_screen":      ["lock screen", "lock laptop", "lock pc", "laptop lock", "pc lock"],
        "sleep_mode":       ["sleep pc", "sleep laptop", "sleep mode", "pc ko sulao", "laptop sleep"]
    }
    
    matched_action = None
    for action, triggers in media_shortcuts.items():
        if any(trigger == text_lower or text_lower.startswith(trigger + " ") or text_lower.endswith(" " + trigger) for trigger in triggers):
            matched_action = action
            break
            
    if matched_action:
        res = control_system_os(matched_action)
        return 'command', f"Master, {res}"


    # 7. GENERIC LOCAL APP COMMANDS
    # Only match if the command is short (<= 4 words) to avoid catching conversational sentences
    words = text_lower.split()
    if len(words) <= 4:
        app_name = None
        if text_lower.startswith("open "): app_name = text_lower[5:].strip()
        elif text_lower.startswith("start "): app_name = text_lower[6:].strip()
        elif text_lower.startswith("launch "): app_name = text_lower[7:].strip()
        elif text_lower.endswith(" kholo"): app_name = text_lower[:-6].strip()
        elif text_lower.endswith(" open karo"): app_name = text_lower[:-10].strip()
        elif text_lower.endswith(" start karo"): app_name = text_lower[:-11].strip()
        
        if app_name:
            app_name = re.sub(r'[^\w\s]', '', app_name).strip()
            
        # If we successfully extracted a 1-2 word app name
        if app_name and len(app_name) > 0 and len(app_name.split()) <= 2:
            print(f"[COMMAND EXECUTED] Attempting to launch generic app: {app_name}")
            
            app_map = {
                "whatsapp": "whatsapp:",
                "whatsapp web": "https://web.whatsapp.com",
                "word": "winword",
                "ms word": "winword",
                "excel": "excel",
                "ms excel": "excel",
                "excell": "excel",
                "powerpoint": "powerpnt",
                "spotify": "spotify:",
                "chrome": "chrome",
                "calculator": "calc",
                "calc": "calc",
                "notepad": "notepad",
                "youtube": "https://www.youtube.com",
                "you tube": "https://www.youtube.com",
                "google": "https://www.google.com",
                "chatgpt": "https://chatgpt.com",
                "gmail": "https://mail.google.com",
                "instagram": "https://www.instagram.com",
                "facebook": "https://www.facebook.com",
                "twitter": "https://twitter.com",
                "linkedin": "https://www.linkedin.com",
                "github": "https://github.com",
                "vs code": "code",
                "vscode": "code",
                "settings": "ms-settings:",
                "control panel": "control",
                "cmd": "cmd",
                "command prompt": "cmd"
            }
            
            import difflib
            
            target = None
            if app_name in app_map:
                target = app_map[app_name]
            else:
                matches = difflib.get_close_matches(app_name, app_map.keys(), n=1, cutoff=0.6)
                if matches:
                    print(f"[COMMAND LOG] Fuzzy matched '{app_name}' to '{matches[0]}'")
                    app_name = matches[0]
                    target = app_map[matches[0]]
                else:
                    target = app_name
            try:
                import webbrowser
                if target.startswith("http"):
                    webbrowser.open(target)
                else:
                    os.system(f"start {target}")
                return 'command', f"Master, main {app_name.title()} khol raha hoon."
            except Exception as e:
                print(f"[COMMAND ERROR] Failed to launch {app_name}: {e}")
                return 'command', f"Mujhe {app_name.title()} nahi mila, sahi naam bolo."

    # 8. Fallback to older commands pipeline
    local_result = handle_command(prompt)
    if local_result is not None:
        print(f"[COMMAND EXECUTED] Legacy Command: {local_result}")
        return 'command', local_result
        
    return 'ai', prompt
