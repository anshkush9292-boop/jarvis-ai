import os
import sys

try:
    from PIL import Image
except ImportError:
    print("Installing Pillow...")
    os.system("pip install Pillow")
    from PIL import Image

png_path = r"C:\Users\Acer\.gemini\antigravity\brain\b10e72e3-b259-437d-9cd8-62baf1581fef\jarvis_ai_core_1782052277760.png"
ico_path = r"c:\Users\Acer\Flexora setup\New folder\jarvish agent\jarvis_icon.ico"

print("Converting PNG to ICO...")
img = Image.open(png_path)
img.save(ico_path, format='ICO', sizes=[(256, 256)])
print("Saved ICO file.")

# Now create VBScript to create the desktop shortcut
vbs_path = r"c:\Users\Acer\Flexora setup\New folder\jarvish agent\create_shortcut.vbs"
bat_path = r"C:\Users\Acer\Desktop\Start Jarvis.bat"
desktop = r"C:\Users\Acer\Desktop"

vbs_content = f"""
Set oWS = WScript.CreateObject("WScript.Shell")
sLinkFile = "{desktop}\Jarvis AI.lnk"
Set oLink = oWS.CreateShortcut(sLinkFile)
oLink.TargetPath = "{bat_path}"
oLink.IconLocation = "{ico_path}"
oLink.Description = "Start Jarvis AI Assistant"
oLink.Save
"""

with open(vbs_path, "w") as f:
    f.write(vbs_content)

print("Creating shortcut on Desktop...")
os.system(f'cscript //nologo "{vbs_path}"')

# Remove the old .bat file from desktop since we have the nice shortcut now
if os.path.exists(bat_path):
    # Hide the bat file somewhere else, or just keep it and let the user delete it? 
    # Actually, the .bat is needed for the shortcut to run. We should move the .bat to the Jarvis folder.
    new_bat_path = r"c:\Users\Acer\Flexora setup\New folder\jarvish agent\Start_Jarvis.bat"
    import shutil
    shutil.move(bat_path, new_bat_path)
    
    # Re-create shortcut pointing to the new bat path
    vbs_content = f"""
Set oWS = WScript.CreateObject("WScript.Shell")
sLinkFile = "{desktop}\Jarvis AI.lnk"
Set oLink = oWS.CreateShortcut(sLinkFile)
oLink.TargetPath = "{new_bat_path}"
oLink.IconLocation = "{ico_path}"
oLink.Description = "Start Jarvis AI Assistant"
oLink.Save
"""
    with open(vbs_path, "w") as f:
        f.write(vbs_content)
    os.system(f'cscript //nologo "{vbs_path}"')

# Clean up vbs
if os.path.exists(vbs_path):
    os.remove(vbs_path)

print("DONE! Check your Desktop for the new 'Jarvis AI' icon!")
input("Press Enter to exit...")
