# This file acts as a compatibility wrapper pointing to the new modular commands package.
from commands.browser import handle_browser_commands
from commands.files import handle_files_commands
from commands.system import handle_system_commands
from commands.excel import handle_excel_commands
from commands.seo import handle_seo_commands

def handle_command(text):
    """
    Compatibility function. Delegates to the sub-modules directly.
    """
    if not text:
        return None
        
    text_lower = text.lower().strip()
    
    result = handle_browser_commands(text_lower, text)
    if result is not None:
        return result
        
    result = handle_files_commands(text_lower, text)
    if result is not None:
        return result
        
    result = handle_system_commands(text_lower, text)
    if result is not None:
        return result
        
    result = handle_excel_commands(text_lower, text)
    if result is not None:
        return result
        
    result = handle_seo_commands(text_lower, text)
    if result is not None:
        return result
        
    return None
