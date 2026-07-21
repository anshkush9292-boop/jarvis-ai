import os
import glob
import datetime
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
import base64
from email.mime.text import MIMEText

# If modifying these scopes, delete the file token.json.
SCOPES = [
    'https://www.googleapis.com/auth/calendar',
    'https://www.googleapis.com/auth/spreadsheets',
    'https://www.googleapis.com/auth/gmail.send'
]

def get_google_credentials(allow_interactive=False):
    """
    Retrieves OAuth2 credentials.
    If allow_interactive is False (default for requests), it will NOT launch the blocking browser flow,
    but instead trigger it in a background thread if credentials are invalid/missing.
    """
    creds = None
    root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    token_path = os.path.join(root_dir, 'token.json')
    
    # The token.json file stores the user's access and refresh tokens, and is
    # created automatically when the authorization flow completes for the first time.
    if os.path.exists(token_path):
        try:
            creds = Credentials.from_authorized_user_file(token_path, SCOPES)
        except Exception as e:
            print(f"[GOOGLE API] Error reading token.json: {e}")
            creds = None

    # If there are no (valid) credentials available, let the user log in.
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
            except Exception as e:
                print(f"[GOOGLE API] Error refreshing token: {e}")
                creds = None
        
        if not creds or not creds.valid:
            if not allow_interactive:
                # We are in the request thread. Do NOT block.
                # Trigger the background auth thread if not running.
                start_auth_flow_async()
                return None
            else:
                # Look for client secret file in root directory
                client_secret_files = glob.glob(os.path.join(root_dir, 'client_secret_*.json'))
                cred_file = os.path.join(root_dir, 'credentials.json')
                
                if os.path.exists(cred_file):
                    cred_path = cred_file
                elif client_secret_files:
                    cred_path = client_secret_files[0]
                else:
                    raise FileNotFoundError(
                        "Google Client credentials file not found. Place credentials.json or "
                        "client_secret_*.json in the Jarvis root directory."
                    )
                
                print(f"[GOOGLE API] Launching OAuth authorization flow in background thread using: {cred_path}")
                flow = InstalledAppFlow.from_client_secrets_file(cred_path, SCOPES)
                creds = flow.run_local_server(port=0)
                
                # Save the credentials for the next run
                with open(token_path, 'w') as token:
                    token.write(creds.to_json())
                    print("[GOOGLE API] Successfully saved credentials to token.json")
            
    return creds

import threading
_auth_thread_running = False

def is_google_authorized():
    root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    token_path = os.path.join(root_dir, 'token.json')
    return os.path.exists(token_path)

def start_auth_flow_async():
    global _auth_thread_running
    if _auth_thread_running:
        return
    _auth_thread_running = True
    def run_auth():
        global _auth_thread_running
        try:
            get_google_credentials(allow_interactive=True)
        except Exception as e:
            print(f"[GOOGLE AUTH BACKGROUND ERROR] {e}")
        finally:
            _auth_thread_running = False
            
    t = threading.Thread(target=run_auth, daemon=True)
    t.start()
    print("[GOOGLE API] Started OAuth background flow.")

def get_calendar_service():
    if not is_google_authorized():
        start_auth_flow_async()
        return None
    try:
        creds = get_google_credentials()
        return build('calendar', 'v3', credentials=creds)
    except Exception as e:
        print(f"[GOOGLE CALENDAR ERROR] Could not load service: {e}")
        return None

def get_sheets_service():
    if not is_google_authorized():
        start_auth_flow_async()
        return None
    try:
        creds = get_google_credentials()
        return build('sheets', 'v4', credentials=creds)
    except Exception as e:
        print(f"[GOOGLE SHEETS ERROR] Could not load service: {e}")
        return None

def get_gmail_service():
    if not is_google_authorized():
        start_auth_flow_async()
        return None
    try:
        creds = get_google_credentials()
        return build('gmail', 'v1', credentials=creds)
    except Exception as e:
        print(f"[GOOGLE GMAIL ERROR] Could not load service: {e}")
        return None


# =====================================================================
# CALENDAR SERVICES
# =====================================================================
def get_calendar_events(start_time_iso: str = None, end_time_iso: str = None):
    """
    Fetches events from the user's primary calendar between start_time_iso and end_time_iso.
    Defaults to today (IST) if times are not provided.
    """
    service = get_calendar_service()
    if not service:
        return None
        
    if not start_time_iso or not end_time_iso:
        tz_ist = datetime.timezone(datetime.timedelta(hours=5, minutes=30))
        now = datetime.datetime.now(tz_ist)
        if not start_time_iso:
            start_time_iso = now.replace(hour=0, minute=0, second=0, microsecond=0).isoformat()
        if not end_time_iso:
            end_time_iso = now.replace(hour=23, minute=59, second=59, microsecond=999999).isoformat()
            
    try:
        events_result = service.events().list(
            calendarId='primary',
            timeMin=start_time_iso,
            timeMax=end_time_iso,
            singleEvents=True,
            orderBy='startTime'
        ).execute()
        return events_result.get('items', [])
    except Exception as e:
        print(f"[GOOGLE CALENDAR ERROR] Fetching events failed: {e}")
        return None

def get_todays_meetings():
    """
    Fetches events from the user's primary calendar for today.
    """
    return get_calendar_events()

def create_calendar_event(summary, start_time, end_time, description=None, location=None):
    """
    Creates a new event in the primary calendar.
    start_time and end_time should be ISO format strings or datetime objects.
    """
    service = get_calendar_service()
    if not service:
        return None
        
    if isinstance(start_time, datetime.datetime):
        start_time = start_time.isoformat()
    if isinstance(end_time, datetime.datetime):
        end_time = end_time.isoformat()
        
    event = {
        'summary': summary,
        'location': location,
        'description': description,
        'start': {
            'dateTime': start_time,
            'timeZone': 'Asia/Kolkata',
        },
        'end': {
            'dateTime': end_time,
            'timeZone': 'Asia/Kolkata',
        }
    }
    
    try:
        event = service.events().insert(calendarId='primary', body=event).execute()
        print(f"[GOOGLE CALENDAR] Event created: {event.get('htmlLink')}")
        return event
    except Exception as e:
        print(f"[GOOGLE CALENDAR ERROR] Event creation failed: {e}")
        return None

# =====================================================================
# SHEETS SERVICES
# =====================================================================
def read_google_sheet(spreadsheet_id, range_name):
    """
    Reads values from a specified Google Sheet spreadsheet and range.
    """
    service = get_sheets_service()
    if not service:
        return None
        
    try:
        sheet = service.spreadsheets()
        result = sheet.values().get(spreadsheetId=spreadsheet_id, range=range_name).execute()
        return result.get('values', [])
    except Exception as e:
        print(f"[GOOGLE SHEETS ERROR] Reading sheet failed: {e}")
        return None

def write_to_google_sheet(spreadsheet_id, range_name, values, value_input_option="USER_ENTERED"):
    """
    Appends or updates values in a Google Sheet.
    """
    service = get_sheets_service()
    if not service:
        return False
        
    body = {
        'values': values
    }
    try:
        result = service.spreadsheets().values().append(
            spreadsheetId=spreadsheet_id,
            range=range_name,
            valueInputOption=value_input_option,
            body=body
        ).execute()
        print(f"[GOOGLE SHEETS] {result.get('updates').get('updatedCells')} cells appended.")
        return True
    except Exception as e:
        print(f"[GOOGLE SHEETS ERROR] Writing to sheet failed: {e}")
        return False

# =====================================================================
# GMAIL SERVICES
# =====================================================================
def send_gmail_via_api(to_email, subject, body_text):
    """
    Sends an email using the Gmail API.
    """
    service = get_gmail_service()
    if not service:
        return False
        
    try:
        message = MIMEText(body_text)
        message['to'] = to_email
        message['subject'] = subject
        raw_message = base64.urlsafe_b64encode(message.as_bytes()).decode('utf-8')
        
        body = {
            'raw': raw_message
        }
        
        result = service.users().messages().send(userId='me', body=body).execute()
        print(f"[GMAIL API] Email sent. Message ID: {result.get('id')}")
        return True
    except Exception as e:
        print(f"[GMAIL API ERROR] Sending email failed: {e}")
        return False
