"""One-time Google OAuth setup for Calendar, Sheets, Gmail send."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.google_services import get_google_credentials

if __name__ == "__main__":
    print("\n========================================")
    print("  JARVIS — Google Account Setup")
    print("========================================")
    print("Browser khulega — apna Google account se login karo.")
    print("Permissions: Calendar, Sheets, Gmail send\n")
    try:
        creds = get_google_credentials(allow_interactive=True)
        if creds and creds.valid:
            print("\nSUCCESS: token.json save ho gaya. Ab Calendar/Sheets/Gmail send kaam karenge.")
        else:
            print("\nFAILED: Credentials valid nahi bane. client_secret JSON root folder mein hona chahiye.")
    except Exception as e:
        print(f"\nERROR: {e}")
    input("\nPress Enter to close...")
