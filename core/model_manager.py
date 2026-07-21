"""
Central Gemini model allowlist — prevents invalid model names that cause fake 'limit reached' errors.
"""
import os

# Verified free-tier friendly models (2025-2026). Do NOT add unverified names.
ALLOWED_GEMINI_MODELS = [
    "gemini-2.5-flash-lite",
    "gemini-2.5-flash",
    "gemini-2.0-flash",
    "gemini-2.0-flash-lite",
    "gemini-1.5-flash",
    "gemini-1.5-flash-8b",
    "gemini-1.5-pro",
]

DEFAULT_GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash-lite")


def normalize_model_name(name: str) -> str:
    """Strip models/ prefix for comparison."""
    if not name:
        return ""
    return name.replace("models/", "").strip()


def is_valid_model(name: str) -> bool:
    clean = normalize_model_name(name)
    return clean in ALLOWED_GEMINI_MODELS


def resolve_model(preferred: str = None) -> str:
    """
    Returns a safe model name (without models/ prefix).
    Falls back to DEFAULT if preferred is missing or invalid.
    """
    if preferred:
        clean = normalize_model_name(preferred)
        if clean in ALLOWED_GEMINI_MODELS:
            return clean
        print(f"[MODEL WARN] Invalid model '{preferred}' — falling back to {DEFAULT_GEMINI_MODEL}")
    default = normalize_model_name(DEFAULT_GEMINI_MODEL)
    if default in ALLOWED_GEMINI_MODELS:
        return default
    return ALLOWED_GEMINI_MODELS[0]


def model_full_name(name: str) -> str:
    clean = normalize_model_name(name)
    return f"models/{clean}" if clean and not clean.startswith("models/") else clean
