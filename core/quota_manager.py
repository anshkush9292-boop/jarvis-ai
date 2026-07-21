"""
Tracks real Gemini quota exhaustion so Jarvis stops hammering the API and lying about limits.
"""
import time

_cooldown_until = 0.0
COOLDOWN_SECONDS = 120  # Wait before retrying Gemini after a confirmed 429


def mark_quota_exhausted():
    global _cooldown_until
    _cooldown_until = time.time() + COOLDOWN_SECONDS
    print(f"[QUOTA] Real quota hit — cooling down for {COOLDOWN_SECONDS}s")


def is_in_cooldown() -> bool:
    return time.time() < _cooldown_until


def cooldown_remaining() -> int:
    return max(0, int(_cooldown_until - time.time()))


def clear_cooldown():
    global _cooldown_until
    _cooldown_until = 0.0
