import time
import threading
import asyncio
import string
import speech_recognition as sr

# Wake word variants — user can say any of these to activate Jarvis
WAKE_WORDS = [
    "jarvis", "hey jarvis", "ok jarvis", "oi jarvis",
    "jarvis sun", "jarvis suno", "haan jarvis", "hello jarvis"
]

def is_wake_word(text):
    """Check if any wake word variant is present in the text."""
    text_lower = text.lower().strip()
    text_clean = text_lower.translate(str.maketrans('', '', string.punctuation))
    return any(wake in text_clean for wake in WAKE_WORDS)

def extract_command_after_wake(text):
    """Extract the command portion after the wake word from the same phrase.
    E.g., 'Hey Jarvis open Notepad' → 'open Notepad'
    Returns None if no command found after wake word."""
    text_lower = text.lower().strip()
    text_clean = text_lower.translate(str.maketrans('', '', string.punctuation))
    # Try longer wake phrases first so 'hey jarvis' matches before 'jarvis'
    sorted_wakes = sorted(WAKE_WORDS, key=len, reverse=True)
    for wake in sorted_wakes:
        idx = text_clean.find(wake)
        if idx != -1:
            after = text[idx + len(wake):].strip()
            if after:
                return after
    return None

class STTEngine:
    def __init__(self, energy_threshold=3000):
        self.recognizer = sr.Recognizer()
        self.recognizer.energy_threshold = energy_threshold
        self.recognizer.dynamic_energy_threshold = True   # Adapts to background noise
        self.recognizer.dynamic_energy_adjustment_damping = 0.15
        self.recognizer.dynamic_energy_ratio = 1.5
        self.recognizer.pause_threshold = 0.8             # Faster end-of-speech detection
        self.recognizer.phrase_threshold = 0.3
        self.recognizer.non_speaking_duration = 0.4
        self.recognizer.operation_timeout = 10             # Timeout for Google API call
        self.is_listening = False
        self.is_paused = False

    def calibrate(self, source, duration=1):
        print("[STT] Calibrating for ambient noise...")
        self.recognizer.adjust_for_ambient_noise(source, duration=duration)
        if self.recognizer.energy_threshold < 3000:
            self.recognizer.energy_threshold = 3000
        print(f"[STT] Calibrated energy threshold: {self.recognizer.energy_threshold}")

    def _recognize_with_retry(self, audio, language, max_retries=2):
        last_error = None
        for attempt in range(max_retries + 1):
            try:
                text = self.recognizer.recognize_google(
                    audio,
                    language=language,
                    show_all=False
                )
                if text:
                    return text.strip(), True
                return None, False
            except sr.UnknownValueError:
                return None, False
            except sr.RequestError as e:
                last_error = e
                if attempt < max_retries:
                    wait = 0.5 * (attempt + 1)
                    time.sleep(wait)
            except Exception as e:
                last_error = e
                break
        return None, False

    def listen_and_transcribe(self, source, phrase_time_limit=8, timeout=8, skip_noise_filter=False):
        try:
            audio = self.recognizer.listen(source, timeout=timeout, phrase_time_limit=phrase_time_limit)
            
            # English first
            text, success = self._recognize_with_retry(audio, "en-IN")
            if text:
                print(f"[STT] Heard: {text}")
            if not text:
                # Fallback Hindi
                text, success = self._recognize_with_retry(audio, "hi-IN")
            
            if text:
                # Filter out background noise single words unless wake word or skipping filter
                if not skip_noise_filter:
                    words = text.split()
                    if len(words) <= 2:
                        clean_text = text.lower().strip()
                        if not is_wake_word(clean_text):
                            print(f"[STT NOISE FILTER] Ignored short background phrase: '{text}'")
                            return None
                return text
            return None
        except sr.WaitTimeoutError:
            return None
        except Exception as e:
            print(f"[STT ERROR] {e}")
            return None

    def transcribe_audio_data(self, audio_data, max_retries=2):
        text, success = self._recognize_with_retry(audio_data, "en-IN", max_retries=max_retries)
        if text:
            return text, "en-IN"

        text, success = self._recognize_with_retry(audio_data, "hi-IN", max_retries=max_retries)
        if text:
            return text, "hi-IN"

        return None, "unrecognized"

    def continuous_listen(self, callback, loop):
        """Runs permanently in a background thread."""
        print("[JARVIS STT] Continuous listen thread started")
        self.is_listening = True
        
        try:
            with sr.Microphone() as source:
                self.calibrate(source, duration=1)
                print("[STT] Wake word continuous listening started...")
                
                while self.is_listening:
                    if self.is_paused:
                        time.sleep(1)
                        continue
                    try:
                        # Listen for wake word
                        print("[STT] Listening for wake word...")
                        audio = self.recognizer.listen(source, timeout=1, phrase_time_limit=5)
                        text, success = self._recognize_with_retry(audio, "en-IN")
                        if text:
                            print(f"[STT] Heard: {text}")
                        
                        if text:
                            print(f"[STT] Checking for wake word in: '{text}'")
                            clean_text = text.lower().strip()
                            clean_text = clean_text.translate(str.maketrans('', '', string.punctuation))
                            
                            if is_wake_word(clean_text):
                                print("[STT] Wake word detected! Listening for command...")
                                
                                # Send 'Listening...' state to UI
                                asyncio.run_coroutine_threadsafe(
                                    callback({"type": "wake_word_state", "state": "listening"}), 
                                    loop
                                )
                                
                                # First check: did the user say the command inline with wake word?
                                # e.g., "Hey Jarvis open Notepad" → extract "open Notepad"
                                inline_command = extract_command_after_wake(text)
                                
                                if inline_command:
                                    command = inline_command
                                    print(f"[STT] Inline command extracted: '{command}'")
                                else:
                                    # No inline command, listen for separate command
                                    command = self.listen_and_transcribe(source, phrase_time_limit=8, timeout=5, skip_noise_filter=True)
                                
                                if command:
                                    print(f"[STT] Command captured: {command}")
                                    print(f"[STT] Putting command in queue: {command}")
                                    # Send command to WebSocket via callback
                                    asyncio.run_coroutine_threadsafe(
                                        callback({"type": "wake_word", "command": command}), 
                                        loop
                                    )
                                else:
                                    print("[STT] No command heard after wake word.")
                                    # Revert UI state
                                    asyncio.run_coroutine_threadsafe(
                                        callback({"type": "wake_word_state", "state": "standby"}), 
                                        loop
                                    )
                    except sr.WaitTimeoutError:
                        continue
                    except Exception as e:
                        # Temporary issue (like mic locked), just continue
                        time.sleep(1)
        except Exception as outer_e:
            print(f"[STT FATAL] Continuous listen thread crashed: {outer_e}")
