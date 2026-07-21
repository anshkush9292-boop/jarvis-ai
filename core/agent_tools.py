import os
import subprocess

def create_file(filepath: str, content: str) -> str:
    """
    Creates a new file with the specified content.
    If the path is relative, it creates it on the Windows Desktop.
    
    Args:
        filepath: The path or name of the file to create (e.g. 'todo.txt').
        content: The exact text content to write inside the file.
        
    Returns:
        str: A success message with the file path, or an error message.
    """
    try:
        # Resolve to absolute path on Desktop if it's a relative path
        if not os.path.isabs(filepath):
            desktop_path = os.path.join(os.environ.get("USERPROFILE", "C:\\"), "Desktop")
            filepath = os.path.join(desktop_path, filepath)
            
        # Ensure directory exists
        os.makedirs(os.path.dirname(filepath), exist_ok=True)
            
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(content)
        return f"Success: File successfully created at {filepath}"
    except Exception as e:
        return f"Error creating file: {e}"

def run_os_command(command: str) -> str:
    """
    Executes a raw shell command on the user's Windows machine.
    Use this to perform advanced actions like creating directories, moving files, checking system info, or running scripts.
    
    Args:
        command: The Windows cmd or powershell command to execute.
        
    Returns:
        str: The standard output of the command or an error message.
    """
    try:
        result = subprocess.run(command, shell=True, capture_output=True, text=True, timeout=15)
        if result.returncode == 0:
            return f"Command Executed Successfully. Output:\n{result.stdout.strip()}"
        else:
            return f"Command Failed (Code {result.returncode}). Error:\n{result.stderr.strip()}"
    except Exception as e:
        return f"Exception executing command: {e}"

def search_web(query: str) -> str:
    """
    Searches the web for the given query and returns the top 5 search results.
    Use this when the user asks you to look up information, check news, find websites, or search the internet.
    
    Args:
        query: The search query to look up.
        
    Returns:
        str: Summarized search results containing titles, URLs, and snippets.
    """
    try:
        import urllib.request
        import urllib.parse
        import json
        import os
        from dotenv import load_dotenv
        load_dotenv()

        serper_key = os.getenv("SERPER_API_KEY")
        if serper_key:
            print(f"[SEARCH] Performing Serper.dev query: '{query}'")
            url = "https://google.serper.dev/search"
            payload = json.dumps({"q": query, "num": 5})
            headers = {
                'X-API-KEY': serper_key,
                'Content-Type': 'application/json'
            }
            req = urllib.request.Request(url, data=payload.encode('utf-8'), headers=headers, method='POST')
            with urllib.request.urlopen(req, timeout=10) as response:
                res_data = json.loads(response.read().decode('utf-8'))
                
            results = []
            for item in res_data.get("organic", [])[:5]:
                title = item.get("title", "")
                link = item.get("link", "")
                snippet = item.get("snippet", "")
                results.append(f"Title: {title}\nURL: {link}\nSnippet: {snippet}\n")
                
            if results:
                return "\n---\n".join(results)

        print("[SEARCH] Serper key missing — falling back to DDG scraping")
        return _search_web_ddg_fallback(query)
    except Exception as e:
        print(f"[SEARCH ERROR] Serper failed: {e}. Trying DDG fallback...")
        return _search_web_ddg_fallback(query)

def _search_web_ddg_fallback(query: str) -> str:
    try:
        import urllib.request
        import urllib.parse
        import html
        import re
        
        url = f"https://html.duckduckgo.com/html/?q={urllib.parse.quote(query)}"
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/110.0.0.0 Safari/537.36"
            }
        )
        with urllib.request.urlopen(req, timeout=10) as response:
            raw_html = response.read().decode("utf-8")
            
        blocks = raw_html.split('class="result results_links')
        if len(blocks) <= 1:
            return "No results found."
            
        results = []
        for block in blocks[1:6]:
            url_match = re.search(r'href="([^"]+)"[^>]*class="result__url"', block)
            if not url_match:
                url_match = re.search(r'class="result__url"[^>]*href="([^"]+)"', block)
                
            title_text_match = re.search(r'class="result__url"[^>]*>(.*?)</a>', block, re.DOTALL)
            snippet_match = re.search(r'class="result__snippet"[^>]*>(.*?)</a>', block, re.DOTALL)
            
            if url_match and title_text_match:
                raw_url = url_match.group(1)
                parsed_url = raw_url
                if "uddg=" in raw_url:
                    try:
                        param_str = raw_url.split("uddg=")[1].split("&")[0]
                        parsed_url = urllib.parse.unquote(param_str)
                    except:
                        pass
                elif raw_url.startswith("//"):
                    parsed_url = "https:" + raw_url
                    
                title = re.sub('<[^<]+?>', '', title_text_match.group(1)).strip()
                title = html.unescape(title)
                
                snippet = ""
                if snippet_match:
                    snippet = re.sub('<[^<]+?>', '', snippet_match.group(1)).strip()
                    snippet = html.unescape(snippet)
                    
                results.append(f"Title: {title}\nURL: {parsed_url}\nSnippet: {snippet}\n")
                
        if not results:
            return "No results found or failed to parse search page."
            
        return "\n---\n".join(results)
    except Exception as e:
        return f"Error performing web search fallback: {e}"

def read_webpage(url: str) -> str:
    """
    Fetches the content of a public webpage/URL and extracts the clean text.
    Use this when the user gives you a link and asks you to read, summarize, or analyze it.
    
    Args:
        url: The web URL to read (e.g. 'https://example.com/info').
        
    Returns:
        str: The clean text content of the webpage, or an error message.
    """
    try:
        import urllib.request
        import urllib.parse
        
        # Ensure url starts with http or https
        if not url.startswith("http://") and not url.startswith("https://"):
            url = "https://" + url
            
        print(f"[READER] Fetching page content via Jina Reader: {url}")
        jina_url = f"https://r.jina.ai/{url}"
        
        req = urllib.request.Request(
            jina_url,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/110.0.0.0 Safari/537.36"
            }
        )
        with urllib.request.urlopen(req, timeout=15) as response:
            clean_text = response.read().decode("utf-8", errors="ignore")
            
        if clean_text and len(clean_text.strip()) > 100:
            return clean_text[:15000] # Return first 15,000 characters
            
        print("[READER] Jina returned empty or too short. Falling back to local scraper...")
        return _read_webpage_local_fallback(url)
    except Exception as e:
        print(f"[READER ERROR] Jina Reader failed: {e}. Trying local fallback...")
        return _read_webpage_local_fallback(url)

def _read_webpage_local_fallback(url: str) -> str:
    try:
        import urllib.request
        import html
        import re
        
        # Ensure url starts with http or https
        if not url.startswith("http://") and not url.startswith("https://"):
            url = "https://" + url
            
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/110.0.0.0 Safari/537.36"
            }
        )
        with urllib.request.urlopen(req, timeout=10) as response:
            content_type = response.headers.get('Content-Type', '')
            if 'text/html' not in content_type and 'text/plain' not in content_type:
                return f"Unsupported content type: {content_type}. Can only read text or HTML webpages."
            raw_data = response.read().decode("utf-8", errors="ignore")
            
        if 'text/plain' in content_type:
            return raw_data[:12000]
            
        raw_data = re.sub(r'<script[^>]*>([\s\S]*?)</script>', '', raw_data)
        raw_data = re.sub(r'<style[^>]*>([\s\S]*?)</style>', '', raw_data)
        clean_text = re.sub(r'<[^>]+>', ' ', raw_data)
        clean_text = html.unescape(clean_text)
        clean_text = re.sub(r'\s+', ' ', clean_text).strip()
        
        if not clean_text:
            return "Webpage parsed, but no text content was found."
            
        return clean_text[:12000]
    except Exception as e:
        return f"Error reading webpage fallback: {e}"

def describe_screenshot(user_prompt: str) -> str:
    """
    Takes a screenshot of the user's active screen and uses Gemini Vision to analyze it based on the user_prompt.
    Use this when the user asks you to 'look at my screen', 'explain what is open on my desktop',
    'help with this error on my screen', or anything related to viewing the screen.
    
    Args:
        user_prompt: What the user wants to know about the screenshot (e.g. 'Identify the coding error' or 'What windows are open?').
        
    Returns:
        str: Gemini's detailed analysis of the screen screenshot.
    """
    try:
        from PIL import ImageGrab
        import google.generativeai as genai
        import os
        
        # 1. Take screenshot
        # Try PIL ImageGrab first
        img = None
        try:
            img = ImageGrab.grab()
        except Exception as e:
            raise RuntimeError(f"Screen capture failed. Ensure Jarvis is running in an interactive Windows desktop session. Error: {e}")
            
        # 2. Check if image is valid
        if not img:
            return "Error: Captured image is empty."
            
        # 3. Call Gemini Vision API
        # We use gemini-1.5-flash as it is fast and supports multimodal inputs
        model_name = os.getenv("GEMINI_MODEL", "gemini-2.5-flash-lite")
        # Ensure it's a model that supports vision
        if "gemini" not in model_name.lower():
            model_name = "gemini-2.5-flash-lite"
            
        model = genai.GenerativeModel(model_name=model_name)
        
        # We pass the PIL Image object directly to Gemini
        # It handles PIL Images out of the box!
        response = model.generate_content([img, user_prompt])
        
        if response and response.text:
            return response.text.strip()
        else:
            return "Error: Gemini returned an empty analysis of the screenshot."
            
    except Exception as e:
        return f"Error analyzing screenshot: {e}"

def analyze_image(image_path: str, prompt: str) -> str:
    """
    Analyzes an uploaded image file (PNG, JPEG, WEBP, etc.) using Gemini Vision based on the user's prompt.
    Use this when the user uploads an image or refers to an attached/uploaded image file and wants you to
    analyze, explain, or answer questions about it.
    
    Args:
        image_path: The file path to the image to analyze (e.g. 'temp/uploaded_pic.png').
        prompt: What the user wants to know about the image (e.g. 'Read the text in this image' or 'What is in this picture?').
        
    Returns:
        str: Gemini's detailed analysis of the image.
    """
    try:
        from PIL import Image
        import google.generativeai as genai
        import os
        
        # Resolve path
        if not os.path.isabs(image_path):
            workspace_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            full_path = os.path.join(workspace_dir, image_path)
            if os.path.exists(full_path):
                image_path = full_path
            else:
                temp_path = os.path.join(workspace_dir, "temp", os.path.basename(image_path))
                if os.path.exists(temp_path):
                    image_path = temp_path
                    
        if not os.path.exists(image_path):
            return f"Error: Image file not found at {image_path}. Please check the path."
            
        img = Image.open(image_path)
        
        model_name = os.getenv("GEMINI_MODEL", "gemini-2.5-flash-lite")
        if "gemini" not in model_name.lower():
            model_name = "gemini-2.5-flash-lite"
            
        model = genai.GenerativeModel(model_name=model_name)
        response = model.generate_content([img, prompt])
        
        if response and response.text:
            return response.text.strip()
        else:
            return "Error: Gemini returned an empty response for the image analysis."
            
    except Exception as e:
        return f"Error analyzing image file: {e}"

def control_system_os(action: str) -> str:
    """
    Controls Windows operating system level states and media automation controls.
    
    Args:
        action: The action to perform. Allowed values:
                'volume_up' (increase system volume)
                'volume_down' (decrease system volume)
                'volume_mute' (mute/unmute system volume)
                'media_play_pause' (play or pause active music/video)
                'media_next' (skip to the next track)
                'media_prev' (go back to the previous track)
                'lock_screen' (lock the Windows desktop screen)
                'sleep_mode' (put the computer to sleep/suspend state)
                
    Returns:
        str: A message indicating the result of the action.
    """
    try:
        import ctypes
        import subprocess
        
        # Virtual Key Codes
        VK_VOLUME_MUTE = 0xAD
        VK_VOLUME_DOWN = 0xAE
        VK_VOLUME_UP = 0xAF
        VK_MEDIA_NEXT_TRACK = 0xB0
        VK_MEDIA_PREV_TRACK = 0xB1
        VK_MEDIA_PLAY_PAUSE = 0xB3
        
        def press_key(vk):
            ctypes.windll.user32.keybd_event(vk, 0, 0, 0)      # Key down
            ctypes.windll.user32.keybd_event(vk, 0, 2, 0)      # Key up (2 is KEYEVENTF_KEYUP)
            
        action_clean = action.lower().strip()
        
        if action_clean == "volume_up":
            # Press volume up key 5 times to make a noticeable change
            for _ in range(5):
                press_key(VK_VOLUME_UP)
            return "System volume increased."
            
        elif action_clean == "volume_down":
            # Press volume down key 5 times
            for _ in range(5):
                press_key(VK_VOLUME_DOWN)
            return "System volume decreased."
            
        elif action_clean == "volume_mute":
            press_key(VK_VOLUME_MUTE)
            return "System volume muted/unmuted."
            
        elif action_clean == "media_play_pause":
            press_key(VK_MEDIA_PLAY_PAUSE)
            return "Media play/pause command sent."
            
        elif action_clean == "media_next":
            press_key(VK_MEDIA_NEXT_TRACK)
            return "Skipped to next track."
            
        elif action_clean == "media_prev":
            press_key(VK_MEDIA_PREV_TRACK)
            return "Went back to previous track."
            
        elif action_clean == "lock_screen":
            ctypes.windll.user32.LockWorkStation()
            return "Windows session locked successfully."
            
        elif action_clean == "sleep_mode":
            # Use PowerShell to properly suspend (sleep) the PC without shutting it down
            subprocess.run(
                'powershell -Command "Add-Type -Assembly System.Windows.Forms; '
                '[System.Windows.Forms.Application]::SetSuspendState(\'Suspend\', $false, $false)"',
                shell=True
            )
            return "PC sleep/suspend command initiated successfully."
            
        else:
            return f"Error: Action '{action}' is not supported. Use: volume_up, volume_down, volume_mute, media_play_pause, media_next, media_prev, lock_screen, sleep_mode."
            
    except Exception as e:
        return f"Error executing OS command: {e}"


def read_emails(email_address: str = "", app_password: str = "", count: int = 10, provider: str = "gmail", important_only: bool = True) -> str:
    """
    Reads and triages emails from Gmail/Outlook via IMAP.
    By default filters to IMPORTANT mails only — skips newsletters and promos.
    Set important_only=False to list all recent emails.
    """
    from core.email_brain import fetch_and_triage_emails
    from dotenv import load_dotenv
    load_dotenv()

    if not email_address:
        email_address = os.getenv("GMAIL_EMAIL", "").strip()
    if not app_password:
        app_password = os.getenv("GMAIL_APP_PASSWORD", "").strip()

    if not email_address or not app_password:
        return (
            "Email credentials not configured. "
            "Master, please fill in GMAIL_EMAIL and GMAIL_APP_PASSWORD in the .env file."
        )

    result = fetch_and_triage_emails(count=max(count, 20), important_only=important_only)
    if result:
        return result

    # Fallback to legacy full fetch if triage module fails
    import imaplib
    import email
    from email.header import decode_header
    import ssl
    from dotenv import load_dotenv
    load_dotenv()
    
    # Auto-load from env if not provided
    if not email_address:
        email_address = os.getenv("GMAIL_EMAIL", "").strip()
    if not app_password:
        app_password = os.getenv("GMAIL_APP_PASSWORD", "").strip()
    
    if not email_address or not app_password:
        return (
            "Email credentials not configured. "
            "Master, please fill in GMAIL_EMAIL and GMAIL_APP_PASSWORD in the .env file. "
            "Get your App Password from: https://myaccount.google.com/apppasswords"
        )
    
    try:
        provider_clean = provider.lower().strip()
        
        # IMAP server config
        if "gmail" in email_address.lower() or provider_clean == "gmail":
            imap_host = "imap.gmail.com"
            imap_port = 993
        elif "outlook" in email_address.lower() or "hotmail" in email_address.lower() or "live" in email_address.lower() or provider_clean == "outlook":
            imap_host = "outlook.office365.com"
            imap_port = 993
        else:
            imap_host = "imap.gmail.com"
            imap_port = 993
        
        def decode_str(s):
            if s is None:
                return ""
            if isinstance(s, bytes):
                return s.decode("utf-8", errors="ignore")
            decoded_parts = decode_header(s)
            result = []
            for part, enc in decoded_parts:
                if isinstance(part, bytes):
                    result.append(part.decode(enc or "utf-8", errors="ignore"))
                else:
                    result.append(str(part))
            return " ".join(result)
        
        context = ssl.create_default_context()
        mail = imaplib.IMAP4_SSL(imap_host, imap_port, ssl_context=context)
        mail.login(email_address, app_password)
        mail.select("INBOX")
        
        # Search for all emails, newest first
        status, messages = mail.search(None, "ALL")
        if status != "OK":
            return "Error: Could not search inbox."
        
        email_ids = messages[0].split()
        if not email_ids:
            return "Inbox is empty."
        
        latest_ids = email_ids[-count:][::-1]  # newest first
        
        results = []
        for i, eid in enumerate(latest_ids):
            try:
                status, msg_data = mail.fetch(eid, "(RFC822)")
                if status != "OK":
                    continue
                raw = msg_data[0][1]
                msg = email.message_from_bytes(raw)
                
                subject = decode_str(msg.get("Subject", "(No Subject)"))
                sender = decode_str(msg.get("From", "Unknown"))
                date = decode_str(msg.get("Date", ""))[:25]
                
                # Get plain text body preview
                body_preview = ""
                if msg.is_multipart():
                    for part in msg.walk():
                        if part.get_content_type() == "text/plain" and "attachment" not in str(part.get("Content-Disposition", "")):
                            payload = part.get_payload(decode=True)
                            if payload:
                                body_preview = payload.decode("utf-8", errors="ignore").strip()[:120]
                                break
                else:
                    payload = msg.get_payload(decode=True)
                    if payload:
                        body_preview = payload.decode("utf-8", errors="ignore").strip()[:120]
                
                results.append(
                    f"{i+1}. Subject: {subject}\n"
                    f"   From: {sender}\n"
                    f"   Date: {date}\n"
                    f"   Preview: {body_preview[:100]}..."
                )
            except Exception:
                continue
        
        mail.logout()
        
        if not results:
            return "No emails found in inbox."
        
        return f"Latest {len(results)} emails from {email_address}:\n\n" + "\n\n".join(results)
        
    except imaplib.IMAP4.error as imap_err:
        return (
            f"IMAP Login Failed: {imap_err}. "
            "For Gmail: Make sure IMAP is enabled in Gmail Settings > Forwarding and POP/IMAP. "
            "Also ensure you are using a Google App Password (not regular password). "
            "Go to myaccount.google.com/apppasswords to create one."
        )
    except Exception as e:
        return f"Error reading emails: {e}"

def google_calendar_get_events(start_time_iso: str = None, end_time_iso: str = None) -> str:
    """
    Fetches events/meetings from the user's primary Google Calendar for a given time range.
    
    Args:
        start_time_iso: ISO-formatted start time string (e.g., '2026-06-23T00:00:00+05:30'). If omitted, defaults to the start of today.
        end_time_iso: ISO-formatted end time string (e.g., '2026-06-23T23:59:59+05:30'). If omitted, defaults to the end of today.
        
    Returns:
        str: Formatted list of events or error message.
    """
    try:
        from core.google_services import get_calendar_events, is_google_authorized
        events = get_calendar_events(start_time_iso, end_time_iso)
        if events is None:
            if not is_google_authorized():
                return "Error: Google account is not authorized. Please tell the user to check their browser tab to authorize."
            return "Error: Failed to fetch calendar events. Check internet connection."
            
        if not events:
            return "No events scheduled for this period."
            
        res = []
        for e in events:
            summary = e.get('summary', '(No Title)')
            start = e.get('start', {}).get('dateTime') or e.get('start', {}).get('date', '')
            end = e.get('end', {}).get('dateTime') or e.get('end', {}).get('date', '')
            res.append(f"- '{summary}' from {start} to {end}")
        return "\n".join(res)
    except Exception as e:
        return f"Error: {e}"

def google_calendar_add_event(summary: str, start_time: str, end_time: str, description: str = None, location: str = None) -> str:
    """
    Adds a new event to the user's primary Google Calendar.
    
    Args:
        summary: Title/Summary of the event (e.g., 'Project Discussion').
        start_time: ISO-formatted start time string (e.g., '2026-06-23T15:00:00').
        end_time: ISO-formatted end time string (e.g., '2026-06-23T16:00:00').
        description: Optional details about the event.
        location: Optional physical or virtual location of the event.
        
    Returns:
        str: Success or failure message with event details.
    """
    try:
        from core.google_services import create_calendar_event
        event = create_calendar_event(summary, start_time, end_time, description, location)
        if event:
            return f"Success: Event '{summary}' created successfully in Google Calendar. Link: {event.get('htmlLink')}"
        return "Error: Event creation failed."
    except Exception as e:
        return f"Error: {e}"

def google_sheets_read(spreadsheet_id: str, range_name: str) -> str:
    """
    Reads cells from a Google Sheet spreadsheet for a given range (e.g. 'Sheet1!A1:C10').
    
    Args:
        spreadsheet_id: The ID of the spreadsheet to read (can be found in its URL).
        range_name: The A1 notation range to read.
        
    Returns:
        str: Cell values formatted as text, or error message.
    """
    try:
        from core.google_services import read_google_sheet
        data = read_google_sheet(spreadsheet_id, range_name)
        if data is None:
            return "Error: Could not read Google Sheet."
        if not data:
            return "Sheet or range is empty."
        rows = [", ".join([str(val) for val in row]) for row in data]
        return "\n".join(rows)
    except Exception as e:
        return f"Error reading sheet: {e}"

def google_sheets_write(spreadsheet_id: str, range_name: str, values: list) -> str:
    """
    Appends or writes new rows of data into a Google Sheet spreadsheet.
    
    Args:
        spreadsheet_id: The ID of the spreadsheet to write to.
        range_name: The range or sheet name to append/update.
        values: A 2D list representing the rows and columns to write (e.g., [['Name', 'Age'], ['Ansh', 22]]).
        
    Returns:
        str: Success or failure message.
    """
    try:
        from core.google_services import write_to_google_sheet
        success = write_to_google_sheet(spreadsheet_id, range_name, values)
        if success:
            return f"Success: Appended {len(values)} rows to spreadsheet."
        return "Error: Could not write to Google Sheet."
    except Exception as e:
        return f"Error writing sheet: {e}"

def google_gmail_send(to_email: str, subject: str, body: str) -> str:
    """
    Sends an email using Google Gmail API.
    
    Args:
        to_email: Recipient's email address.
        subject: Subject of the email.
        body: Plain text body of the email.
        
    Returns:
        str: Success or failure message.
    """
    try:
        from core.google_services import send_gmail_via_api
        success = send_gmail_via_api(to_email, subject, body)
        if success:
            return f"Success: Email sent to {to_email} via Gmail API."
        return "Error: Failed to send email via Gmail API."
    except Exception as e:
        return f"Error sending email: {e}"

def add_reminder_tool(text: str, minutes_from_now: int) -> str:
    """
    Sets a reminder for the user.
    
    Args:
        text: The reminder message (e.g., 'Take a break').
        minutes_from_now: How many minutes from now to set the reminder (e.g., 5).
        
    Returns:
        str: Success or failure message.
    """
    try:
        from core.reminders import add_relative_reminder
        reminder = add_relative_reminder(text, minutes=minutes_from_now)
        if reminder:
            return f"Success: Reminder set for '{text}' in {minutes_from_now} minutes."
        return "Error: Could not set reminder."
    except Exception as e:
        return f"Error setting reminder: {e}"

def list_reminders_tool() -> str:
    """
    Lists all upcoming active reminders.
    
    Returns:
        str: List of upcoming reminders or empty message.
    """
    try:
        from core.reminders import get_active_reminders
        reminders = get_active_reminders()
        if not reminders:
            return "You have no upcoming active reminders."
        res = []
        for r in reminders:
            res.append(f"- ID: {r.get('id')} | '{r.get('text')}' due at {r.get('due_time')}")
        return "\n".join(res)
    except Exception as e:
        return f"Error listing reminders: {e}"

def add_note_tool(text: str) -> str:
    """
    Creates a new quick note for the user.
    
    Args:
        text: The note content to write.
        
    Returns:
        str: Success message.
    """
    try:
        from core.notes import add_note
        note = add_note(text)
        if note:
            return f"Success: Note saved: '{text}'"
        return "Error: Could not save note."
    except Exception as e:
        return f"Error saving note: {e}"

def list_notes_tool() -> str:
    """
    Retrieves all quick notes saved by the user.
    
    Returns:
        str: List of saved notes.
    """
    try:
        from core.notes import get_all_notes
        notes = get_all_notes()
        if not notes:
            return "You have no saved notes."
        res = []
        for n in notes:
            res.append(f"- [{n.get('id')}]: {n.get('text')}")
        return "\n".join(res)
    except Exception as e:
        return f"Error listing notes: {e}"
def git_commit_all(message: str = None) -> str:
    """
    Stages all changes (unstaged and staged), commits them (with a smart AI-generated message if None),
    and pushes to the remote repository.
    
    Args:
        message: Optional custom commit message. If not provided, Gemini generates one from the git diff.
        
    Returns:
        str: Status message indicating success or failure.
    """
    import os
    import git
    from datetime import datetime
    
    repo_path = os.getcwd()
    try:
        repo = git.Repo(repo_path)
        
        # Check if dirty
        if not repo.is_dirty(untracked_files=True):
            return "Master, repository clean hai. Commit karne ke liye koi changes nahi hain."
            
        if not message:
            diff = repo.git.diff('--cached')
            if not diff:
                diff = repo.git.diff()
                
            if diff:
                message = _generate_commit_message_with_gemini(diff)
            else:
                message = f"Auto-update: {datetime.now().strftime('%d %b %I:%M %p')}"
                
        # Stage all changes
        repo.git.add(A=True)
        repo.index.commit(message)
        
        # Push to remote origin
        try:
            origin = repo.remote(name='origin')
            origin.push()
            push_status = "aur remote origin pe push bhi kar diya hai."
        except Exception as push_err:
            push_status = f"lekin push fail ho gaya ({push_err}). Locally commit successfully save ho gaya hai."
            
        return f"✅ Changes commit ho gaye: '{message}' {push_status}"
    except git.exc.InvalidGitRepositoryError:
        return "❌ Ye folder Git repository nahi hai. Isse Git repository banane ke liye folder mein `git init` chalao."
    except Exception as e:
        return f"❌ Git action fail ho gaya: {str(e)}"

def git_status() -> str:
    """
    Returns the current git status of the project, including modified, deleted, and untracked files.
    
    Returns:
        str: Text output of git status.
    """
    import os
    import git
    
    repo_path = os.getcwd()
    try:
        repo = git.Repo(repo_path)
        status_text = repo.git.status()
        return f"📊 *Git Status:*\n```\n{status_text}\n```"
    except git.exc.InvalidGitRepositoryError:
        return "❌ Ye folder Git repository nahi hai. Isse Git repository banane ke liye folder mein `git init` chalao."
    except Exception as e:
        return f"❌ Git status check fail ho gaya: {str(e)}"

def _generate_commit_message_with_gemini(diff: str) -> str:
    try:
        import google.generativeai as genai
        from dotenv import load_dotenv
        load_dotenv()
        
        api_key = os.getenv("GEMINI_API_KEY")
        if api_key:
            genai.configure(api_key=api_key)
            model = genai.GenerativeModel("gemini-2.5-flash-lite")
            prompt = (
                "Write a concise, professional Git commit message based on the following diff. "
                "Use the Conventional Commits format (e.g., 'feat: add support for X' or 'fix: resolve Y'). "
                "Do NOT include any markdown, code blocks, or extra text. Just the single-line commit message itself.\n\n"
                f"DIFF:\n{diff[:4000]}"
            )
            response = model.generate_content(prompt)
            if response and response.text:
                return response.text.strip().replace("`", "").replace("'", "")
    except Exception as e:
        print(f"[GIT AI ERROR] Failed to generate commit message: {e}")
        
    from datetime import datetime
    return f"Auto-update: {datetime.now().strftime('%d %b %I:%M %p')}"


# Export the tools as a list for Gemini
AGENT_TOOLS = [
    create_file, 
    run_os_command, 
    search_web, 
    read_webpage, 
    describe_screenshot, 
    analyze_image, 
    control_system_os, 
    read_emails,
    google_calendar_get_events,
    google_calendar_add_event,
    google_sheets_read,
    google_sheets_write,
    google_gmail_send,
    add_reminder_tool,
    list_reminders_tool,
    add_note_tool,
    list_notes_tool,
    git_commit_all,
    git_status
]



