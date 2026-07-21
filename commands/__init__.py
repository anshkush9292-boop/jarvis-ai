from .browser import handle_browser_commands
from .files import handle_files_commands
from .system import handle_system_commands
from .excel import handle_excel_commands
from .seo import handle_seo_commands
from .internet import handle_internet_commands

def handle_command(text):
    """
    Checks if the user text matches any local command patterns.
    If matched, executes the command and returns the string response.
    If not matched, returns None (which indicates the query should go to Gemini).
    """
    if not text:
        return None
        
    text_lower = text.lower().strip()
    
    # 1. Browser commands
    result = handle_browser_commands(text_lower, text)
    if result is not None:
        return result
        
    # 2. Files and Apps commands
    result = handle_files_commands(text_lower, text)
    if result is not None:
        return result
        
    # 3. System commands
    result = handle_system_commands(text_lower, text)
    if result is not None:
        return result
        
    # 4. Excel commands (skeleton)
    result = handle_excel_commands(text_lower, text)
    if result is not None:
        return result
        
    # 5. SEO commands (skeleton)
    result = handle_seo_commands(text_lower, text)
    if result is not None:
        return result
        
    # 6. Internet commands (News, Weather)
    result = handle_internet_commands(text_lower, text)
    if result is not None:
        return result
        
    return None
