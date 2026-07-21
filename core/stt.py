import time
import speech_recognition as sr


class STTEngine:
    def __init__(self, energy_threshold=4000):
        self.recognizer = sr.Recognizer()
        self.recognizer.energy_threshold = energy_threshold
        self.recognizer.dynamic_energy_threshold = True   # Adapts to background noise
        self.recognizer.dynamic_energy_adjustment_damping = 0.15
        self.recognizer.dynamic_energy_ratio = 1.5
        self.recognizer.pause_threshold = 1.2             # Slightly faster end-of-speech detection
        self.recognizer.phrase_threshold = 0.3
        self.recognizer.non_speaking_duration = 0.4
        self.recognizer.operation_timeout = 10             # Timeout for Google API call

    def calibrate(self, source, duration=2):
        print("[STT] Calibrating for ambient noise...")
        self.recognizer.adjust_for_ambient_noise(source, duration=duration)
        if self.recognizer.energy_threshold < 3000:
            self.recognizer.energy_threshold = 3000
        print(f"[STT] Calibrated energy threshold: {self.recognizer.energy_threshold}")

    def _recognize_with_retry(self, audio, language, max_retries=2):
        """
        Calls recognize_google with retry logic.
        Google's free API randomly returns 400 Bad Request — retrying fixes it.
        Returns (text, True) on success, (None, False) on UnknownValue, raises on hard failure.
        """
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
                # Audio was processed but speech not recognized — don't retry
                return None, False
            except sr.RequestError as e:
                last_error = e
                if attempt < max_retries:
                    wait = 0.5 * (attempt + 1)
                    print(f"[STT RETRY] Google API RequestError on attempt {attempt+1}/{max_retries+1} ({language}): {e}. Retrying in {wait}s...")
                    time.sleep(wait)
                else:
                    print(f"[STT ERROR] Google API failed after {max_retries+1} attempts ({language}): {e}")
            except Exception as e:
                last_error = e
                print(f"[STT ERROR] Unexpected error ({language}): {e}")
                break

        return None, False

    def listen_and_transcribe(self, source, phrase_time_limit=10, timeout=8):
        """
        Listens to user voice and returns transcribed text.
        Tries en-IN first (with retry), then hi-IN (with retry).
        """
        try:
            audio = self.recognizer.listen(source, timeout=timeout, phrase_time_limit=phrase_time_limit)

            # Try English (India) with retry
            text, success = self._recognize_with_retry(audio, "en-IN")
            if text:
                return text

            # Fallback to Hindi with retry
            text, success = self._recognize_with_retry(audio, "hi-IN")
            if text:
                return text

            return None
        except sr.WaitTimeoutError:
            return None
        except Exception as e:
            print(f"[STT ERROR] {e}")
            return None

    def transcribe_audio_data(self, audio_data, max_retries=2):
        """
        Transcribes pre-recorded audio data (from file upload).
        Uses retry logic for Google API reliability.
        Returns (transcription, language) tuple.
        """
        # Try English (India)
        text, success = self._recognize_with_retry(audio_data, "en-IN", max_retries=max_retries)
        if text:
            return text, "en-IN"

        # Fallback to Hindi
        text, success = self._recognize_with_retry(audio_data, "hi-IN", max_retries=max_retries)
        if text:
            return text, "hi-IN"

        return None, "unrecognized"
