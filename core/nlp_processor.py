"""
Lightweight Hinglish NLP layer — normalizes speech/STT quirks before routing.
No heavy ML deps; uses synonym maps + difflib fuzzy matching.
"""
import re
import unicodedata
from difflib import SequenceMatcher

# Common STT / typing mistakes → canonical phrase fragment
TYPO_MAP = {
    "gimini": "gemini",
    "jeminie": "gemini",
    "jervis": "jarvis",
    "jarvish": "jarvis",
    "jarevis": "jarvis",
    "meating": "meeting",
    "schedual": "schedule",
    "calender": "calendar",
    "wether": "weather",
    "temprature": "temperature",
    "temperture": "temperature",
    "reminder": "reminder",
    "remindar": "reminder",
    "emial": "email",
    "gmial": "gmail",
    "gmal": "gmail",
    "scrrenshot": "screenshot",
    "screnshot": "screenshot",
    "volum": "volume",
    "voluem": "volume",
    "whatsapp": "whatsapp",
    "watsapp": "whatsapp",
    "watssap": "whatsapp",
}

# Hinglish phrase aliases → intent hint (substring replaced for router matching)
PHRASE_ALIASES = [
    (r"\bkitna baje\b", "time batao"),
    (r"\bkitne baje\b", "time batao"),
    (r"\bsamay kya\b", "time batao"),
    (r"\bwaqt kya\b", "time batao"),
    (r"\baaj ka din\b", "aaj kya date hai"),
    (r"\bmausam\b", "weather kya hai"),
    (r"\bbarish\b", "weather kya hai"),
    (r"\bmail check\b", "email check karo"),
    (r"\bgmail check\b", "email check karo"),
    (r"\bmeeting\b", "meetings"),
    (r"\bmeating\b", "meetings"),
    (r"\bnotes dikhao\b", "meri notes dikhao"),
    (r"\breminder dikhao\b", "reminders dikhao"),
    (r"\bpc health\b", "system status"),
    (r"\bdiagnostic\b", "system diagnostics"),
    (r"\bcamera check\b", "webcam check karo"),
    (r"\bwebcam check\b", "webcam check karo"),
    (r"\bcamera kharab\b", "webcam check karo"),
]

# Intent buckets for fuzzy scoring (best match boosts normalized query)
INTENT_PHRASES = {
    "time": ["time batao", "kitna baje", "what time", "samay", "waqt"],
    "date": ["date batao", "aaj ki date", "tarikh", "what is the date"],
    "weather": ["weather", "mausam", "temperature"],
    "email": ["email", "mail", "inbox", "gmail"],
    "calendar": ["meeting", "calendar", "schedule", "appointment"],
    "briefing": ["good morning", "briefing", "digest"],
    "notes": ["notes", "note list"],
    "reminders": ["reminder", "reminders"],
    "diagnostics": ["diagnostics", "system status", "pc health"],
    "camera": ["webcam", "camera check", "camera problem"],
    "media": ["volume", "play", "pause", "mute", "next song"],
}


def _ratio(a: str, b: str) -> float:
    return SequenceMatcher(None, a, b).ratio()


def normalize_text(text: str) -> str:
    """Clean and normalize user text for routing."""
    if not text:
        return ""
    t = str(text).strip()
    t = unicodedata.normalize("NFKC", t)
    t = t.lower()
    t = re.sub(r"\s+", " ", t)
    for wrong, right in TYPO_MAP.items():
        t = re.sub(rf"\b{re.escape(wrong)}\b", right, t)
    for pattern, replacement in PHRASE_ALIASES:
        t = re.sub(pattern, replacement, t, flags=re.IGNORECASE)
    return t.strip()


def detect_intent_hint(text: str) -> str | None:
    """Return best intent bucket name or None."""
    norm = normalize_text(text)
    if not norm:
        return None
    best_intent = None
    best_score = 0.0
    for intent, phrases in INTENT_PHRASES.items():
        for phrase in phrases:
            if phrase in norm:
                return intent
            score = _ratio(norm, phrase)
            if score > best_score:
                best_score = score
                best_intent = intent
    if best_score >= 0.72:
        return best_intent
    return None


def enhance_query(text: str) -> str:
    """
    Returns normalized query for intent_router / engine.
    Preserves original casing intent but applies typo fixes and aliases.
    """
    if not text or not str(text).strip():
        return text or ""
    original = str(text).strip()
    normalized = normalize_text(original)
    if normalized != original.lower().strip():
        print(f"[NLP] Normalized: '{original}' → '{normalized}'")
    return normalized if normalized else original


def extract_entities(text: str) -> dict:
    """Extract simple entities: numbers, times, app names."""
    norm = normalize_text(text)
    entities = {}
    nums = re.findall(r"\b(\d+)\b", norm)
    if nums:
        entities["numbers"] = nums
    time_match = re.search(r"\b(\d{1,2})\s*(?:baje|pm|am|:\d{2})\b", norm)
    if time_match:
        entities["time_hint"] = time_match.group(0)
    return entities
