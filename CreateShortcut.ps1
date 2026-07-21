# PowerShell script to create a Windows Desktop shortcut to launch Jarvis
$WshShell = New-Object -ComObject WScript.Shell
$DesktopPath = [Environment]::GetFolderPath("Desktop")
$Shortcut = $WshShell.CreateShortcut("$DesktopPath\Jarvis.lnk")
$Shortcut.TargetPath = "$PSScriptRoot\launcher.bat"
$Shortcut.WorkingDirectory = "$PSScriptRoot"
$Shortcut.Description = "Launch Jarvis AI Desktop Assistant"
$Shortcut.Save()

Write-Host "=========================================================="
Write-Host "SUCCESS: Desktop shortcut 'Jarvis.lnk' has been created!"
Write-Host "You can now launch Jarvis directly from your Desktop."
Write-Host "=========================================================="
