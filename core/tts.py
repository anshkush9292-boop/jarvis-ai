import re
import os
import hashlib
import shutil
import asyncio
import edge_tts
from dotenv import load_dotenv

load_dotenv()

class TTSEngine:
    def __init__(self, rate=155, volume=1.0, voice_id="hi-IN-SwaraNeural"):
        self.rate = rate
        self.volume = volume
        # Use natural Hindi neural voice
        self.voice_id = voice_id if voice_id else "hi-IN-SwaraNeural"
        self.elevenlabs_api_key = os.getenv("ELEVENLABS_API_KEY")
        # ElevenLabs is opt-in only — default voice is free edge-tts (hi-IN-SwaraNeural)
        self.elevenlabs_enabled = os.getenv("ELEVENLABS_ENABLED", "").strip().lower() in ("1", "true", "yes")

        
        # Persistent TTS cache directory in the workspace root
        self.cache_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tts_cache")
        os.makedirs(self.cache_dir, exist_ok=True)

    def apply_phonetic_hindi(self, text):
        """
        Replaces common English words in Hinglish conversations with Devanagari equivalents.
        This allows the hi-IN voice to pronounce them cleanly and naturally,
        without letter-by-letter spelling or glitchy accents.
        """
        phonetic_map = {
            r'\bmaster\b': 'मास्टर',
            r'\bfocus\b': 'फ़ोकस',
            r'\bmode\b': 'मोड',
            r'\blofi\b': 'लो-फ़ाई',
            r'\bmusic\b': 'म्यूजिक',
            r'\bsong\b': 'सॉन्ग',
            r'\bplay\b': 'प्ले',
            r'\bpause\b': 'पॉज़',
            r'\bvolume\b': 'वॉल्यूम',
            r'\bmute\b': 'म्यूट',
            r'\bunmute\b': 'अनम्यूट',
            r'\bscreen\b': 'स्क्रीन',
            r'\block\b': 'लॉक',
            r'\bsleep\b': 'स्लीप',
            r'\blaptop\b': 'लैपटॉप',
            r'\bpc\b': 'पीसी',
            r'\bcomputer\b': 'कंप्यूटर',
            r'\bserver\b': 'सर्वर',
            r'\bsystem\b': 'सिस्टम',
            r'\bonline\b': 'ऑनलाइन',
            r'\boffline\b': 'ऑफलाइन',
            r'\bdiagnostics\b': 'डायग्नोस्टिक्स',
            r'\bgemini\b': 'जेमिनी',
            r'\bollama\b': 'ओलामा',
            r'\bapi\b': 'एपीआई',
            r'\bkey\b': 'की',
            r'\bkeys\b': 'कीज़',
            r'\bactive\b': 'एक्टिव',
            r'\bunlocked\b': 'अनलॉक',
            r'\bactivated\b': 'एक्टिवेट',
            r'\bdeactivated\b': 'डीएक्टिवेट',
            r'\bokay\b': 'ओके',
            r'\bok\b': 'ओके',
            r'\bhello\b': 'हैलो',
            r'\bhi\b': 'हाय',
            r'\bready\b': 'रेडी',
            r'\bclear\b': 'क्लियर',
            r'\bchat\b': 'चैट',
            r'\bhistory\b': 'हिस्ट्री',
            r'\bspotify\b': 'स्पॉटिफ़ाई',
            r'\byoutube\b': 'यूट्यूब',
            r'\bchrome\b': 'क्रोम',
            r'\bvscode\b': 'वीएस कोड',
            r'\binternet\b': 'इंटरनेट',
            r'\bgoogle\b': 'गूगल',
            r'\bwhatsapp\b': 'व्हाट्सएप',
            r'\berror\b': 'एरर',
            r'\bfact\b': 'फ़ैक्ट',
            r'\bfacts\b': 'फ़ैक्ट्स',
            r'\bmemory\b': 'मेमोरी',
            r'\bsave\b': 'सेव',
            r'\bdiscard\b': 'डिस्कार्ड',
            r'\breject\b': 'रिजेक्ट',
            r'\bapprove\b': 'अप्रूव',
            r'\bpending\b': 'पेंडिंग',
            r'\bcommand\b': 'कमांड',
            r'\bcommands\b': 'कमांड्स',
            r'\btool\b': 'टूल',
            r'\btools\b': 'टूल्स',
            r'\bwebpage\b': 'वेबपेज',
            r'\burl\b': 'यूआरएल',
            r'\blink\b': 'लिंक',
            r'\bscreenshot\b': 'स्क्रीनशॉट',
            r'\bimage\b': 'इमेज',
            r'\bfile\b': 'फ़ाइल',
            r'\bfiles\b': 'फ़ाइल्स',
            r'\bupload\b': 'अपलोड',
            r'\banalysis\b': 'एनालिसिस',
            r'\banalyze\b': 'एनालाइज',
            r'\bseconds\b': 'सेकंड्स',
            r'\bminutes\b': 'मिनट्स',
            r'\bhours\b': 'आवर',
            r'\btime\b': 'टाइम',
            r'\bdate\b': 'डेट',
            r'\bday\b': 'डे',
            r'\bworkstation\b': 'वर्कस्टेशन',
            r'\bping\b': 'पिंग',
            r'\bload\b': 'लोड',
            r'\bloading\b': 'लोडिंग',
            r'\bconnection\b': 'कनेक्शन',
            r'\bnetwork\b': 'नेटवर्क',
            r'\bfeatures\b': 'फ़ीचर्स',
            r'\bfeature\b': 'फ़ीचर',
            r'\bapp\b': 'ऐप',
            r'\bapps\b': 'ऐप्स',
            r'\bopen\b': 'ओपन',
            r'\bclose\b': 'क्लोज़',
            r'\bstart\b': 'स्टार्ट',
            r'\bstop\b': 'स्टॉप'
        }
        for pattern, replacement in phonetic_map.items():
            text = re.sub(pattern, replacement, text, flags=re.IGNORECASE)
        return text

    def number_to_hinglish_words(self, text):
        """
        Converts standalone digits/numbers in text to Hinglish spoken words
        so TTS pronounces them naturally instead of spelling them out.
        """
        units = ['', 'ek', 'do', 'teen', 'chaar', 'paanch', 'chhah', 'saat', 'aath', 'nau',
                 'das', 'gyarah', 'barah', 'terah', 'chaudah', 'pandrah', 'solah', 'satrah',
                 'atharah', 'unnis', 'bees']
        tens = ['', '', 'bees', 'tees', 'chaalees', 'pachaas', 'saath', 'sattar', 'assi', 'nabbe']
        
        def convert_num(n):
            if n == 0:
                return 'shoonya'
            if n <= 20:
                return units[n]
            if n < 100:
                t = tens[n // 10]
                u = units[n % 10]
                return f"{t} {u}".strip() if u else t
            if n < 1000:
                h = units[n // 100]
                rest = n % 100
                return f"{h} sau {convert_num(rest)}".strip() if rest else f"{h} sau"
            if n < 100000:
                th = convert_num(n // 1000)
                rest = n % 1000
                return f"{th} hazaar {convert_num(rest)}".strip() if rest else f"{th} hazaar"
            return str(n)  # fallback for very large numbers
        
        def replace_number(match):
            try:
                num = int(match.group())
                if 0 <= num <= 99999:
                    return convert_num(num)
            except Exception:
                pass
            return match.group()
        
        # Replace standalone digit sequences (not part of URLs or file paths)
        text = re.sub(r'(?<![/\\.@#])\b(\d+)\b(?![/\\.])', replace_number, text)
        return text

    def clean_text(self, text):
        if not text or not str(text).strip():
            return "Master, main sun raha hoon."
        original = str(text).strip()
        # Base regex cleanup
        text = re.sub(r'\*+', '', original)
        text = re.sub(r'#+\s*', '', text)
        text = re.sub(r'^[\-\•]\s*', '', text, flags=re.MULTILINE)
        text = re.sub(r'https?://\S+', '', text)
        text = re.sub(r'[^\w\s.,!?\'";:\-()\u0900-\u097F₹$%@/\\]', ' ', text)
        text = re.sub(r'\s+', ' ', text).strip()
        
        if len(text) < 3:
            text = re.sub(r'[^\w\s.,!?\'"\u0900-\u097F]', ' ', original)
            text = re.sub(r'\s+', ' ', text).strip()[:400]
        
        if len(text) < 2:
            return "Master, main sun raha hoon."
        
        text = self.number_to_hinglish_words(text)
        
        if "hi-IN" in self.voice_id:
            text = self.apply_phonetic_hindi(text)
            
        return text

    def _speak_pyttsx3_fallback(self, text, filepath):
        """Offline fallback when edge-tts fails."""
        try:
            import pyttsx3
            engine = pyttsx3.init()
            engine.setProperty('rate', 165)
            engine.save_to_file(text[:10000], filepath.replace('.mp3', '.wav'))
            engine.runAndWait()
            wav_path = filepath.replace('.mp3', '.wav')
            if os.path.exists(wav_path) and os.path.getsize(wav_path) > 0:
                # Copy wav as output — browsers play wav too
                shutil.copy2(wav_path, filepath.replace('.mp3', '.wav'))
                return wav_path
        except Exception as e:
            print(f"[TTS FALLBACK WARN] pyttsx3 failed: {e}")
        return None

    async def async_speak_to_file(self, text, filepath):
        cleaned = self.clean_text(text)
        if not cleaned:
            cleaned = "Master, main sun raha hoon."
            
        # Generate cache key based on voice properties and content
        cache_key = f"{cleaned}_{self.voice_id}_{self.rate}_{self.volume}"
        text_hash = hashlib.md5(cache_key.encode('utf-8')).hexdigest()
        cached_filepath = os.path.join(self.cache_dir, f"{text_hash}.mp3")
        
        # Check cache hit
        if os.path.exists(cached_filepath):
            try:
                shutil.copy2(cached_filepath, filepath)
                print(f"[TTS CACHE HIT] Reusing cached speech for hash: {text_hash}")
                return True
            except Exception as cache_err:
                print(f"[TTS CACHE WARN] Copy from cache failed: {cache_err}. Re-synthesizing.")

        # Cache miss - synthesize speech
        try:
            synthesized_successfully = False
            
            if self.elevenlabs_enabled and self.elevenlabs_api_key:
                import requests
                # Use environment voice ID if current voice_id is Edge-TTS Neural, else use voice_id
                el_voice_id = os.getenv("ELEVENLABS_VOICE_ID", "pNInz6obpgDQGcFmaJgB") if "Neural" in self.voice_id else self.voice_id
                url = f"https://api.elevenlabs.io/v1/text-to-speech/{el_voice_id}"
                headers = {
                    "xi-api-key": self.elevenlabs_api_key,
                    "Content-Type": "application/json"
                }
                data = {
                    "text": cleaned,
                    "model_id": "eleven_multilingual_v2",
                    "voice_settings": {"stability": 0.5, "similarity_boost": 0.75}
                }
                response = await asyncio.to_thread(requests.post, url, json=data, headers=headers)
                if response.status_code == 200:
                    with open(cached_filepath, "wb") as f:
                        f.write(response.content)
                    synthesized_successfully = True
                else:
                    print(f"[TTS ERROR] ElevenLabs API Error: {response.text}")
                    with open("error.log", "a") as f:
                        f.write(f"ELEVENLABS ERROR: {response.text}\n")
                    # Fallback to edge-tts if ElevenLabs fails
            
            if not synthesized_successfully:
                # edge-tts rate format is e.g., "+0%", "+10%"
                rate_str = "+20%"
                try:
                    communicate = edge_tts.Communicate(cleaned, self.voice_id, rate=rate_str)
                    await communicate.save(cached_filepath)
                    synthesized_successfully = True
                except Exception as edge_err:
                    print(f"[TTS ERROR] edge-tts Communicate.save failed: {type(edge_err).__name__}: {edge_err}")
                    with open("error.log", "a") as f:
                        f.write(f"EDGE-TTS ERROR: {type(edge_err).__name__}: {edge_err}\n")
                    raise  # re-raise so outer except catches it

            if synthesized_successfully and os.path.exists(cached_filepath):
                # Verify output is not empty
                file_size = os.path.getsize(cached_filepath)
                if file_size == 0:
                    print(f"[TTS ERROR] Synthesized file is empty (0 bytes): {cached_filepath}")
                    os.remove(cached_filepath)
                    return False
                shutil.copy2(cached_filepath, filepath)
                print(f"[TTS CACHE MISS] Synthesized and cached speech for hash: {text_hash} ({file_size} bytes)")
                return True
                
            return False
        except Exception as e:
            print(f"[TTS ERROR] edge-tts async_speak_to_file failed: {e}")
            # pyttsx3 offline fallback
            wav_path = self._speak_pyttsx3_fallback(cleaned, filepath)
            if wav_path and os.path.exists(wav_path) and os.path.getsize(wav_path) > 0:
                print(f"[TTS FALLBACK OK] pyttsx3 saved: {wav_path}")
                return True
            with open("error.log", "a") as f:
                f.write(f"TTS INTERNAL ERROR: {str(e)}\n")
            return False

    def set_properties(self, voice_id=None, rate=None, volume=None):
        if voice_id is not None:
            self.voice_id = voice_id if voice_id else "hi-IN-SwaraNeural"
        if rate is not None:
            self.rate = rate
        if volume is not None:
            self.volume = volume

    def speak_to_file(self, text, filepath):
        """Synchronous wrapper for async_speak_to_file if needed."""
        try:
            return asyncio.run(self.async_speak_to_file(text, filepath))
        except Exception as e:
            print(f"[TTS ERROR] edge-tts sync wrapper failed: {e}")
            return False
            
    def speak(self, text, status_callback=None):
        """Legacy blocking speak function."""
        pass
