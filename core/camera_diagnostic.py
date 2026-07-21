"""
Windows webcam / camera diagnostic for Jarvis.
Jarvis itself does NOT use the webcam for vision — only desktop screenshots.
This module helps Master troubleshoot hardware/driver issues.
"""
import os
import re
import subprocess
import sys


def _run_powershell(script: str, timeout: int = 12) -> str:
    try:
        result = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script],
            capture_output=True,
            text=True,
            timeout=timeout,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        out = (result.stdout or "") + (result.stderr or "")
        return out.strip()
    except subprocess.TimeoutExpired:
        return "TIMEOUT: PowerShell query took too long."
    except Exception as e:
        return f"ERROR: {e}"


def scan_camera_devices() -> list:
    """Return list of camera-related PnP devices (exclude audio false positives)."""
    script = (
        "Get-PnpDevice -ErrorAction SilentlyContinue | "
        "Where-Object { "
        "$_.Class -eq 'Camera' -or "
        "($_.FriendlyName -match 'camera|webcam|integrated cam|hp hd|lenovo easycamera|chicony|sunplus|realtek.*cam' "
        "-and $_.FriendlyName -notmatch 'audio|microphone|mic') "
        "} | "
        "Select-Object Status,Class,FriendlyName,InstanceId | "
        "ConvertTo-Json -Compress"
    )
    raw = _run_powershell(script)
    devices = []
    if not raw or raw.startswith("ERROR") or raw.startswith("TIMEOUT"):
        return devices
    try:
        import json
        data = json.loads(raw)
        if isinstance(data, dict):
            data = [data]
        for d in data:
            devices.append({
                "status": d.get("Status", "Unknown"),
                "class": d.get("Class", ""),
                "name": d.get("FriendlyName", "Unknown"),
                "id": d.get("InstanceId", ""),
            })
    except Exception:
        # Fallback: parse text lines
        for line in raw.splitlines():
            if "camera" in line.lower() or "webcam" in line.lower():
                devices.append({"status": "Unknown", "name": line.strip(), "class": "", "id": ""})
    return devices


def check_privacy_settings() -> dict:
    """Check if Windows camera privacy allows desktop apps."""
    script = (
        "$path = 'HKLM:\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\CapabilityAccessManager\\ConsentStore\\webcam'; "
        "if (Test-Path $path) { Get-ItemProperty $path | Select-Object Value | ConvertTo-Json -Compress } "
        "else { '{\"value\":\"unknown\"}' }"
    )
    raw = _run_powershell(script)
    allow = "unknown"
    if "Allow" in raw:
        allow = "Allow"
    elif "Deny" in raw:
        allow = "Deny"
    return {"system_camera_access": allow, "raw": raw[:200]}


def run_full_diagnostic() -> dict:
    devices = scan_camera_devices()
    privacy = check_privacy_settings()

    ok_devices = [d for d in devices if str(d.get("status", "")).lower() == "ok"]
    disabled = [d for d in devices if str(d.get("status", "")).lower() in ("error", "unknown", "degraded")]

    if not devices:
        status = "not_detected"
        summary = (
            "Master, system mein koi webcam device detect nahi hua. "
            "Iska matlab driver missing hai, camera disable hai, ya hardware fault ho sakta hai."
        )
        fixes = [
            "Device Manager kholo → Cameras / Imaging devices dekho.",
            "Agar yellow warning hai → right click → Update driver / Enable device.",
            "Settings → Privacy → Camera → 'Let desktop apps access camera' ON karo.",
            "Agar device list mein camera hi nahi → BIOS mein camera enabled hai check karo.",
            "Laptop pe Fn key + camera icon try karo (physical kill switch).",
            "Last option: manufacturer se camera driver download karo.",
        ]
    elif disabled and not ok_devices:
        status = "disabled_or_error"
        summary = (
            f"Master, camera mila par status theek nahi hai ({len(disabled)} device problem mein)."
        )
        fixes = [
            "Device Manager → camera → Enable device.",
            "Driver update karo ya uninstall → scan for hardware changes.",
            "Windows Settings → Privacy → Camera access ON.",
        ]
    elif ok_devices:
        status = "ok"
        names = ", ".join(d["name"] for d in ok_devices[:3])
        summary = f"Master, webcam driver level pe theek lag raha hai: {names}."
        fixes = [
            "Agar app mein kaam nahi karta → browser/camera app permission check karo.",
            "Zoom/Camera app test karo — agar wahan bhi fail → privacy ya antivirus block ho sakta hai.",
        ]
    else:
        status = "partial"
        summary = "Master, camera devices mili hain par status unclear hai."
        fixes = ["Device Manager aur Privacy settings check karo."]

    return {
        "status": status,
        "summary": summary,
        "devices": devices,
        "privacy": privacy,
        "fixes": fixes,
        "jarvis_note": (
            "Jarvis abhi webcam use nahi karta — sirf desktop screenshot (describe_screenshot) "
            "aur uploaded images (analyze_image). Webcam fix alag Windows/driver issue hai."
        ),
    }


def format_diagnostic_report() -> str:
    d = run_full_diagnostic()
    lines = [d["summary"], "", "Devices:"]
    if d["devices"]:
        for dev in d["devices"]:
            lines.append(f"  • [{dev.get('status','?')}] {dev.get('name','Unknown')}")
    else:
        lines.append("  • Koi camera device nahi mili (WMI/PnP empty).")
    lines.append("")
    lines.append("Suggested fixes:")
    for i, fix in enumerate(d["fixes"], 1):
        lines.append(f"  {i}. {fix}")
    lines.append("")
    lines.append(d["jarvis_note"])
    return "\n".join(lines)
