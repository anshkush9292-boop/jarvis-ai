import webbrowser
import urllib.parse

def handle_browser_commands(text_lower, raw_text):
    """
    Handles web-browser related commands using robust keyword matching.
    Returns: response text if matched, None otherwise.
    """
    # 1. Search Query
    if any(phrase in text_lower for phrase in ["search karo", "search for", "google pe search", "google search"]):
        query = ""
        for phrase in ["google pe search karo", "search google for", "google search", "search for", "search karo"]:
            if phrase in text_lower:
                parts = raw_text.lower().split(phrase)
                if len(parts) > 1 and parts[1].strip():
                    query = parts[1].strip()
                    break
        
        if not query:
            if "search" in text_lower:
                parts = raw_text.lower().split("search")
                if len(parts) > 1:
                    query = parts[1].strip()
        
        if query:
            url = f"https://www.google.com/search?q={urllib.parse.quote(query)}"
            print(f"[COMMAND LOG] Executing search query url: {url}")
            webbrowser.open(url)
            return f"Bhai, maine Google pe '{query}' search kar liya hai."
        return "Bhai, search karne ke liye query toh bolo."

    # 2. YouTube
    if "youtube" in text_lower:
        if any(w in text_lower for w in ["kholo", "open", "chalao"]):
            print("[COMMAND LOG] Executing browser: open youtube.com")
            webbrowser.open("https://www.youtube.com")
            return "YouTube khol diya hai."

    # 3. Google Homepage
    if "google" in text_lower:
        if any(w in text_lower for w in ["kholo", "open"]):
            print("[COMMAND LOG] Executing browser: open google.com")
            webbrowser.open("https://www.google.com")
            return "Google homepage khol diya hai."

    # 4. Generic Browser Open
    if "browser" in text_lower or "internet" in text_lower or "chrome" in text_lower:
        if any(w in text_lower for w in ["kholo", "open"]):
            print("[COMMAND LOG] Executing browser: open default browser")
            webbrowser.open("https://www.google.com")
            return "Browser khol diya hai, bhai."

    return None
