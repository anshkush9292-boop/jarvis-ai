import subprocess
import sys

# UPGRADE 1: Suppress CMD window flashing on Windows (from Mark-L)
if sys.platform == "win32":
    _original_popen = subprocess.Popen
    def _silent_popen(*args, **kwargs):
        if sys.platform == "win32":
            kwargs.setdefault("creationflags", 0)
            kwargs["creationflags"] |= subprocess.CREATE_NO_WINDOW
        return _original_popen(*args, **kwargs)
    subprocess.Popen = _silent_popen

import os
import sys
import shutil
import json
import traceback
import time
from fastapi import FastAPI, UploadFile, File, Form, HTTPException, Query, Body, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse, FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

# Server start time for uptime tracking
_SERVER_START_TIME = time.time()
_SESSION_MESSAGE_COUNT = 0
_RESPONSE_TIMES = []  # last 20 response times in ms

# Add current directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Import core engines and error handler
from core.engine import JarvisCore
from core.tts import TTSEngine
from core.stt import STTEngine
from core.error_handler import get_last_error, handle_error
from memory.manager import (
    load_long_term_memory,
    save_long_term_memory,
    update_long_term_fact,
    get_active_pending,
    clear_active_pending,
    promote_active_pending,
    load_short_term_history,
    clear_short_term_history
)
from core.focus_manager import get_focus_status, start_focus_session, stop_focus_session
from core.proactive import (
    check_all as proactive_check_all,
    get_pending_notifications,
    dismiss_notification as proactive_dismiss,
    update_interaction_time,
    get_settings as proactive_settings
)


def log_route_exception(route_name: str, e: Exception):
    exc_type, exc_value, exc_tb = sys.exc_info()
    tb = traceback.extract_tb(exc_tb)
    if tb:
        last_frame = tb[-1]
        filename = last_frame.filename
        line_no = last_frame.lineno
        func_name = last_frame.name
    else:
        filename = "Unknown"
        line_no = 0
        func_name = "Unknown"
    
    tb_str = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
    print(f"\n[ROUTE ERROR] Exception in route {route_name}:")
    print(f"  File: {filename}")
    print(f"  Function: {func_name}")
    print(f"  Line: {line_no}")
    print(f"  Traceback:\n{tb_str}")

app = FastAPI(title="Jarvis Assistant API", version="2.0")
app.mount("/static", StaticFiles(directory="static"), name="static")

# Setup CORS for development testing if needed
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global Engines Instantiation (Lazy Loading)
core = None
tts = None
stt = None
is_backend_ready = False

active_websockets = set()
wake_word_queue = None
startup_greeting_played = False

async def notify_wake_word(data):
    if wake_word_queue:
        await wake_word_queue.put(data)

@app.on_event("startup")
async def startup_event():
    import threading
    import asyncio
    main_loop = asyncio.get_running_loop()
    global wake_word_queue
    wake_word_queue = asyncio.Queue()
    def init_engines():
        global core, tts, stt, is_backend_ready
        try:
            pref_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "personality", "preferences.json")
            voice_rate = 155
            voice_volume = 1.0
            voice_id = None
            if os.path.exists(pref_path):
                try:
                    with open(pref_path, "r", encoding="utf-8") as f:
                        pref = json.load(f)
                        voice_rate = pref.get("voice_rate", 155)
                        voice_volume = pref.get("voice_volume", 1.0)
                        voice_id = pref.get("voice_id", None)
                except Exception:
                    pass

            core = JarvisCore()
            tts = TTSEngine(rate=voice_rate, volume=voice_volume, voice_id=voice_id)
            stt = STTEngine()
            is_backend_ready = True
            print("[SYSTEM] All background engines initialized successfully.")
            # Start wake word listener
            stt_thread = threading.Thread(target=stt.continuous_listen, args=(notify_wake_word, main_loop), daemon=True)
            stt_thread.start()
        except Exception as e:
            handle_error(e, "FastAPI server background initialization failed")
            print(f"[FATAL ERROR] Engines initialization failed: {e}")
            
    thread = threading.Thread(target=init_engines)
    thread.daemon = True
    thread.start()


class MicStateRequest(BaseModel):
    active: bool

@app.post("/api/mic_state")
async def update_mic_state(req: MicStateRequest):
    if stt:
        stt.is_paused = req.active
    return {"success": True, "paused": req.active}

# FIX 1: GET endpoint to serve startup greeting audio file
@app.get("/startup-greeting")
async def get_startup_greeting():
    greeting_path = os.path.join(TEMP_DIR, "startup_greeting.mp3")
    wav_path = greeting_path.replace('.mp3', '.wav')
    if os.path.exists(greeting_path) and os.path.getsize(greeting_path) > 0:
        return FileResponse(greeting_path, media_type="audio/mpeg", filename="greeting.mp3")
    elif os.path.exists(wav_path) and os.path.getsize(wav_path) > 0:
        return FileResponse(wav_path, media_type="audio/wav", filename="greeting.wav")
    raise HTTPException(status_code=404, detail="No greeting audio available")

# ─── Gemini Live Audio Endpoints ───────────────────────────────────────
live_audio_engine = None

@app.post("/live-audio/start")
async def start_live_audio():
    global live_audio_engine
    try:
        from core.live_audio import GeminiLiveAudio
        import asyncio as _asyncio
        
        # Stop any existing session first
        if live_audio_engine and live_audio_engine.is_running:
            await live_audio_engine.stop()
        
        async def on_live_text(text):
            for ws in list(active_websockets):
                try:
                    await ws.send_text(json.dumps({"type": "live_response", "text": text}))
                except Exception:
                    pass
        
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            return {"success": False, "error": "GEMINI_API_KEY not set in .env"}
        
        live_audio_engine = GeminiLiveAudio(api_key, on_live_text)
        # FIX 1: Use create_task so endpoint returns immediately
        # start_session() is a long-running coroutine (infinite audio loop)
        _asyncio.create_task(live_audio_engine.start_session())
        return {"success": True, "message": "Gemini Live Audio session started"}
    except Exception as e:
        import traceback
        traceback.print_exc()
        return {"success": False, "error": f"{type(e).__name__}: {str(e)}"}

@app.post("/live-audio/stop")
async def stop_live_audio():
    global live_audio_engine
    if live_audio_engine:
        await live_audio_engine.stop()
        live_audio_engine = None
        return {"success": True, "message": "Live Audio session stopped"}
    return {"success": False, "error": "No active Live Audio session"}

@app.get("/health")
async def health_check():
    if is_backend_ready:
        return {"status": "ready"}
    return {"status": "initializing"}


# Temp directory setup
TEMP_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "temp")
os.makedirs(TEMP_DIR, exist_ok=True)

class ChatMessage(BaseModel):
    message: str

class SpeakRequest(BaseModel):
    text: str
    max_chars: int = 10000  # Speak full Jarvis replies — no mid-message cutoff

class ReminderRequest(BaseModel):
    text: str
    minutes_from_now: int = 0
    due_time: str = None

class NoteRequest(BaseModel):
    text: str



def _truncate_for_speech(text: str, max_chars: int = 10000) -> str:
    """Only truncate extremely long text; normal replies pass through whole."""
    text = text.strip()
    if len(text) <= max_chars:
        return text
    chunk = text[:max_chars]
    for sep in [". ", "! ", "? ", ".\n", "!\n", "?\n"]:
        idx = chunk.rfind(sep)
        if idx > 80:
            return chunk[: idx + 1].strip()
    return chunk.rstrip() + "..."

class MemoryAddRequest(BaseModel):
    category: str = "user_facts"
    key: str
    value: str

class FocusStartRequest(BaseModel):
    duration_minutes: int
    block_websites: bool = True


# =====================================================================
# STARTUP DIAGNOSTICS LOGGING
# =====================================================================
@app.on_event("startup")
async def startup_event():
    print("\n" + "="*50)
    print("           JARVIS SERVER STARTUP")
    print("="*50)
    print("[OK] FastAPI started")
    
    # Pre-warm TTS cache for instant ack phrases (non-blocking)
    import asyncio
    async def warmup_tts_cache():
        warmup_phrases = [
            "Ek second Master, dekh leta hoon.",
            "Haan Master, abhi mail check karta hoon.",
            "Thik hai Master, ek minute.",
            "System online. Welcome back, Master.",
        ]
        for phrase in warmup_phrases:
            try:
                path = os.path.join(TEMP_DIR, f"warmup_{abs(hash(phrase))}.mp3")
                await tts.async_speak_to_file(phrase, path)
            except Exception as e:
                print(f"[TTS WARMUP WARN] {e}")
        print("[OK] TTS warmup phrases cached")
    asyncio.create_task(warmup_tts_cache())

    # Proactive Assistance background loop
    async def proactive_loop():
        await asyncio.sleep(30)  # Wait 30s after startup before first check
        print("[OK] Proactive Assistance engine started (60s interval)")
        while True:
            try:
                await proactive_check_all()
            except Exception as e:
                print(f"[PROACTIVE ERROR] Background loop: {e}")
            await asyncio.sleep(60)
    asyncio.create_task(proactive_loop())

    # Start Telegram Bot if configured
    try:
        from telegram_bot import start_telegram_bot
        asyncio.create_task(start_telegram_bot())
    except Exception as telegram_err:
        print(f"[WARN] Failed to start Telegram Bot task: {telegram_err}")
    
    # Verify registered routes
    routes = [r.path for r in app.routes]
    print("\n===== REGISTERED ROUTES =====")
    for r in routes:
        print(r)
    print("=============================\n")
    
    if routes:
        print("[OK] Routes loaded")
    else:
        print("[ERROR] No routes registered")
        
    if core.chat:
        print("[OK] Gemini initialized")
    else:
        print("[ERROR] Gemini initialization failed")
        
    try:
        load_long_term_memory()
        print("[OK] Memory loaded")
    except Exception as e:
        print(f"[ERROR] Memory load failed: {e}")
        
    cmd_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "commands")
    if os.path.exists(cmd_dir):
        print("[OK] Commands loaded")
    else:
        print("[ERROR] Commands folder missing")
        
    print("\n--- DEPENDENCY CHECK ---")
    try:
        import speech_recognition
        print("[OK] SpeechRecognition installed: YES")
    except ImportError:
        print("[ERROR] SpeechRecognition installed: NO")
    try:
        import pyaudio
        print("[OK] PyAudio installed: YES")
    except ImportError:
        print("[WARN] PyAudio installed: NO (Only needed for mic input)")
    try:
        import wave
        print("[OK] wave import: YES")
    except ImportError:
        print("[ERROR] wave import: NO")
    print("------------------------\n")
    
    print("="*50 + "\n")

# =====================================================================
# HTTP API ROUTES
# =====================================================================

@app.get("/", response_class=HTMLResponse)
async def serve_ui():
    """Serves the Jarvis HTML interface."""
    print("[ROUTE ENTRY] GET /")
    ui_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "jarvis-ui.html")
    if not os.path.exists(ui_path):
        print("[ROUTE EXIT] GET / -> 404 Not Found")
        raise HTTPException(status_code=404, detail="jarvis-ui.html not found.")
    try:
        with open(ui_path, "r", encoding="utf-8") as f:
            html_content = f.read()
        print("[ROUTE EXIT] GET / -> 200 OK")
        return html_content
    except Exception as e:
        log_route_exception("GET /", e)
        handle_error(e, "Reading jarvis-ui.html failed")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/icon")
async def serve_icon():
    """Serves the Jarvis Core Icon."""
    icon_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "jarvis_icon.ico")
    if os.path.exists(icon_path):
        return FileResponse(icon_path)
    # Fallback if no ico exists
    return HTMLResponse("")

@app.get("/background")
async def serve_background():
    """Serves the Jarvis premium background image."""
    bg_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "jarvis_background.png")
    
    # Check if a new background artifact was generated and copy it over bg_path
    artifact_bg = r"C:\Users\Acer\.gemini\antigravity\brain\b10e72e3-b259-437d-9cd8-62baf1581fef\jarvis_background_1782228192989.png"
    if os.path.exists(artifact_bg):
        try:
            # Overwrite old background with the latest artifact image
            shutil.copy2(artifact_bg, bg_path)
        except Exception as e:
            print(f"[BACKGROUND SERV] Error copying new background: {e}")
            # If copying fails but artifact exists, serve the artifact directly
            return FileResponse(artifact_bg, headers={"Cache-Control": "no-store, no-cache, must-revalidate, max-age=0"})
            
    if os.path.exists(bg_path):
        return FileResponse(bg_path, headers={"Cache-Control": "no-store, no-cache, must-revalidate, max-age=0"})
    return HTMLResponse("")


@app.post("/upload-file")
async def upload_file_endpoint(file: UploadFile = File(...)):
    """
    Accepts file uploads from the frontend and saves them in the temp directory.
    """
    try:
        os.makedirs(TEMP_DIR, exist_ok=True)
        file_path = os.path.join(TEMP_DIR, file.filename)
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        print(f"[SERVER] File uploaded and saved to: {file_path}")
        return {"filename": file.filename, "filepath": file_path, "status": "success"}
    except Exception as e:
        log_route_exception("POST /upload-file", e)
        return {"status": "error", "message": str(e)}

@app.post("/chat")
async def chat_endpoint(payload: ChatMessage):
    """
    Text chat query endpoint.
    Receives JSON: {"message": "..."} and returns the Jarvis response.
    """
    global _SESSION_MESSAGE_COUNT, _RESPONSE_TIMES
    print(f"[ROUTE ENTRY] POST /chat -> payload: {payload.message}")
    update_interaction_time()  # Track activity for proactive break reminders
    t_start = time.time()
    try:
        # Custom container to grab response
        response_container = []
        def ui_callback(text, sender):
            if sender == "jarvis":
                response_container.append(text)

        await core.process_query(
            query=payload.message,
            tts_engine=None,  # No offline speech, handled via /speak on frontend
            ui_callback=ui_callback
        )
        
        reply = response_container[-1] if response_container else "No response generated."
        elapsed_ms = int((time.time() - t_start) * 1000)
        _SESSION_MESSAGE_COUNT += 1
        _RESPONSE_TIMES.append(elapsed_ms)
        if len(_RESPONSE_TIMES) > 20:
            _RESPONSE_TIMES.pop(0)
        print(f"[ROUTE EXIT] POST /chat -> reply: {reply}")
        return {"reply": reply, "mode": core.mode, "status": core.get_status()}
    except Exception as e:
        log_route_exception("POST /chat", e)
        friendly = handle_error(e, "FastAPI /chat route exception")
        return {"reply": friendly}

last_debug_error = None

@app.get("/debug-last-error")
async def get_debug_last_error():
    return {"last_error": last_debug_error}

@app.get("/chat-history")
async def get_chat_history():
    """Returns the short-term chat history to hydrate the UI on reload."""
    from memory.manager import load_short_term_history
    history = load_short_term_history()
    return {"history": history}

@app.post("/listen")
async def listen_endpoint(file: UploadFile = File(...)):
    global last_debug_error
    try:
        print("[MIC STOP] Frontend finished recording")
        print("[WAV CREATED] Audio bytes received at endpoint")
        
        # Ensure imports are available inside try block
        try:
            import pydub
        except ImportError:
            pass # Make pydub optional
            
        import tempfile
        import wave
        import speech_recognition as sr
        
        temp_wav_path = os.path.join(TEMP_DIR, f"upload_{int(time.time())}.wav")
        
        # Stage 1: File saving
        with open(temp_wav_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        
        file_size = os.path.getsize(temp_wav_path)
        print(f"[WAV SAVED] Temp wav saved (Size: {file_size} bytes)")
    except Exception as e:
        tb = traceback.format_exc()
        last_debug_error = tb
        print(f"[ERROR] Failed to save WAV: {e}")
        with open("error.log", "a") as f: f.write(tb + "\n")
        return JSONResponse(status_code=200, content={"stage":"file_save_or_import", "success":False, "error":str(e), "traceback":tb})

    # Verify WAV properties
    wav_info_str = "Unknown"
    try:
        import wave
        with wave.open(temp_wav_path, "rb") as wf:
            channels = wf.getnchannels()
            sample_rate = wf.getframerate()
            sample_width = wf.getsampwidth()
            frames = wf.getnframes()
            duration = frames / float(sample_rate)
            wav_info_str = f"Channels: {channels}, Sample Rate: {sample_rate}, Sample Width: {sample_width}, Duration: {duration:.2f}s"
            print(f"[WAV INFO] {wav_info_str}")
    except Exception as e:
        tb = traceback.format_exc()
        last_debug_error = tb
        with open("error.log", "a") as f: f.write(tb + "\n")
        print(f"[WAV INFO ERROR] WAV verification failed (might not be a valid WAV format): {e}")

    # Stage 2: STT (with retry logic for Google API reliability)
    try:
        print("[STT START] Sending to speech_recognition")
        transcription = None
        stt_lang = "None"
        with sr.AudioFile(temp_wav_path) as source:
            audio_data = stt.recognizer.record(source)
            transcription, stt_lang = stt.transcribe_audio_data(audio_data, max_retries=2)
        
        if transcription:
            print(f"[STT RESULT] Transcription: '{transcription}' (Lang: {stt_lang})")
        else:
            print(f"[STT FAILED] No transcription generated (Lang: {stt_lang})")
        
        if not transcription:
            return JSONResponse(status_code=200, content={"stage":"stt", "success":False, "error":"No transcription generated (unrecognized audio)", "language": stt_lang})
    except Exception as e:
        tb = traceback.format_exc()
        last_debug_error = tb
        with open("error.log", "a") as f: f.write(tb + "\n")
        return JSONResponse(status_code=200, content={"stage":"stt", "success":False, "error":str(e), "traceback":tb})

    # Stage 3: Routing
    try:
        print("[LISTEN] Routing command")
        from router.intent_router import route_intent
        route_type, route_result = await route_intent(transcription)
    except Exception as e:
        tb = traceback.format_exc()
        last_debug_error = tb
        with open("error.log", "a") as f: f.write(tb + "\n")
        return JSONResponse(status_code=200, content={"stage":"routing", "success":False, "error":str(e), "traceback":tb})

    # Stage 4: Gemini / Process Query
    try:
        print("[LISTEN] Sending to Gemini")
        response_container = []
        def ui_callback(text, sender):
            if sender == "jarvis":
                response_container.append(text)

        await core.process_query(
            query=transcription,
            tts_engine=None, 
            ui_callback=ui_callback
        )
        reply = response_container[-1] if response_container else "No response generated."
        print("[LISTEN] Gemini complete")
    except Exception as e:
        tb = traceback.format_exc()
        last_debug_error = tb
        with open("error.log", "a") as f: f.write(tb + "\n")
        return JSONResponse(status_code=200, content={"stage":"gemini", "success":False, "error":str(e), "traceback":tb})

    # Stage 5: Returning response
    try:
        print("[LISTEN] Returning response")
        res = {
            "text": transcription, 
            "reply": reply,
            "success": True,
            "mode": core.mode,
            "status": core.get_status(),
            "debug": {
                "stt_status": "ok",
                "stt_language": stt_lang,
                "wav_info": wav_info_str,
                "intent_router": {
                    "intent": route_type,
                    "route": "command" if route_type == "command" else "Gemini"
                }
            }
        }
        return res
    except Exception as e:
        tb = traceback.format_exc()
        last_debug_error = tb
        with open("error.log", "a") as f: f.write(tb + "\n")
        return JSONResponse(status_code=200, content={"stage":"response_format", "success":False, "error":str(e), "traceback":tb})
    finally:
        if os.path.exists(temp_wav_path):
            try:
                os.remove(temp_wav_path)
            except:
                pass

@app.get("/stt-test")
async def stt_test_endpoint():
    """Generates a dummy WAV and tests the STT engine without the frontend."""
    import wave
    import struct
    import math
    import speech_recognition as sr
    
    test_wav = os.path.join(TEMP_DIR, "test_stt.wav")
    try:
        # Create a simple 1-second 16kHz sine wave to test if STT logic works
        sample_rate = 16000
        duration = 1.0
        frequency = 440.0
        with wave.open(test_wav, 'wb') as wav_file:
            wav_file.setnchannels(1)
            wav_file.setsampwidth(2)
            wav_file.setframerate(sample_rate)
            for i in range(int(sample_rate * duration)):
                value = int(32767.0 * math.cos(frequency * math.pi * float(i) / float(sample_rate)))
                data = struct.pack('<h', value)
                wav_file.writeframesraw(data)
                
        # Now test STT
        with sr.AudioFile(test_wav) as source:
            audio_data = stt.recognizer.record(source)
            transcription, stt_lang = stt.transcribe_audio_data(audio_data, max_retries=2)
            if transcription:
                return {"success": True, "transcription": transcription, "language": stt_lang, "note": "STT recognized audio (likely nonsense because it's a sine wave)"}
            return {"success": True, "transcription": None, "language": stt_lang, "note": "STT processed the audio but couldn't understand it (expected for a sine wave)"}
    except Exception as e:
        tb = traceback.format_exc()
        return JSONResponse(status_code=500, content={"success": False, "error": str(e), "traceback": tb})
    finally:
        if os.path.exists(test_wav):
            try: os.remove(test_wav)
            except: pass

@app.post("/speak")
async def speak_endpoint(payload: SpeakRequest):
    """
    Accepts response text in JSON body, synthesizes MP3 speech audio on disk,
    and returns a standard binary FileResponse.
    """
    print("[ROUTE ENTRY] POST /speak")
    speech_text = _truncate_for_speech(payload.text, payload.max_chars)
    print(f"  [SPEAK INFO] Synthesizing text: '{speech_text[:80]}...'")
    temp_speak_path = os.path.join(TEMP_DIR, f"speak_{int(time.time())}.mp3")
    try:
        success = await tts.async_speak_to_file(speech_text, temp_speak_path)
        # If mp3 failed, check for wav fallback from pyttsx3
        wav_path = temp_speak_path.replace('.mp3', '.wav')
        if not success and os.path.exists(wav_path) and os.path.getsize(wav_path) > 0:
            temp_speak_path = wav_path
            success = True
        if not success:
            print(f"[SPEAK ERROR] TTS returned False — synthesis failed for voice: {tts.voice_id}")
            raise HTTPException(status_code=500, detail=f"Voice synthesis failed (TTS engine returned False). Voice: {tts.voice_id}")
        if not os.path.exists(temp_speak_path):
            print(f"[SPEAK ERROR] TTS returned True but output file missing: {temp_speak_path}")
            raise HTTPException(status_code=500, detail="Voice synthesis failed (output file not created).")
        
        file_size = os.path.getsize(temp_speak_path)
        if file_size == 0:
            print(f"[SPEAK ERROR] TTS output file is empty (0 bytes): {temp_speak_path}")
            raise HTTPException(status_code=500, detail="Voice synthesis failed (empty audio file).")

        print(f"  [SPEAK INFO] Audio generated. File path: {temp_speak_path}, Size: {file_size} bytes")
        print(f"[ROUTE EXIT] POST /speak -> FileResponse")
        media = "audio/wav" if temp_speak_path.endswith('.wav') else "audio/mpeg"
        return FileResponse(
            temp_speak_path, 
            media_type=media, 
            filename="speech.mp3" if media == "audio/mpeg" else "speech.wav",
            headers={"X-File-Path": temp_speak_path, "X-File-Size": str(file_size)}
        )
    except HTTPException:
        raise
    except Exception as e:
        log_route_exception("POST /speak", e)
        handle_error(e, "FastAPI /speak route exception")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/memory")
async def get_memory():
    """Returns long-term facts, goals, projects, and active pending memory reviews."""
    print("[ROUTE ENTRY] GET /memory")
    try:
        lt_mem = load_long_term_memory()
        pending = get_active_pending()
        short_term = load_short_term_history()
        res = {
            "user_facts": lt_mem.get("user_facts", {}),
            "goals": lt_mem.get("goals", []),
            "projects": lt_mem.get("projects", []),
            "pending_approval": pending,
            "short_term_history_count": len(short_term)
        }
        print(f"[ROUTE EXIT] GET /memory -> {res}")
        return res
    except Exception as e:
        log_route_exception("GET /memory", e)
        handle_error(e, "FastAPI /memory GET failed")
        return JSONResponse(status_code=500, content={"error": str(e)})

@app.post("/memory")
async def modify_memory(
    action: str = Query(..., description="Action: approve, reject, add, clear_chat"),
    payload: MemoryAddRequest = None
):
    """Exposes memory management actions (approve, reject, add, clear_chat)."""
    print(f"[ROUTE ENTRY] POST /memory?action={action} -> payload: {payload}")
    try:
        if action == "approve":
            promoted = promote_active_pending()
            core.build_system_instructions()
            core.initialize_gemini()
            res = {"status": "success", "detail": "Pending fact approved and promoted.", "promoted": promoted}
            print(f"[ROUTE EXIT] POST /memory?action={action} -> {res}")
            return res
        
        elif action == "reject":
            clear_active_pending()
            res = {"status": "success", "detail": "Pending fact rejected and cleared."}
            print(f"[ROUTE EXIT] POST /memory?action={action} -> {res}")
            return res
        
        elif action == "clear_chat":
            clear_short_term_history()
            res = {"status": "success", "detail": "Short-term chat history cleared."}
            print(f"[ROUTE EXIT] POST /memory?action={action} -> {res}")
            return res
        
        elif action == "add":
            if not payload or not payload.key or not payload.value:
                raise HTTPException(status_code=400, detail="Missing key/value payload.")
            update_long_term_fact(payload.category, payload.key, payload.value)
            core.build_system_instructions()
            core.initialize_gemini()
            res = {"status": "success", "detail": f"Fact '{payload.key}' added to category '{payload.category}'."}
            print(f"[ROUTE EXIT] POST /memory?action={action} -> {res}")
            return res
        
        else:
            raise HTTPException(status_code=400, detail="Invalid action parameter.")
    except Exception as e:
        log_route_exception("POST /memory", e)
        handle_error(e, f"FastAPI /memory POST action '{action}' failed")
        return JSONResponse(status_code=500, content={"error": str(e)})

@app.delete("/memory")
async def delete_memory(key: str = Query(..., description="Key of the fact to remove")):
    """Deletes a long-term fact memory."""
    print(f"[ROUTE ENTRY] DELETE /memory?key={key}")
    try:
        lt_mem = load_long_term_memory()
        if "user_facts" in lt_mem and key in lt_mem["user_facts"]:
            del lt_mem["user_facts"][key]
            save_long_term_memory(lt_mem)
            core.build_system_instructions()
            core.initialize_gemini()
            res = {"status": "success", "detail": f"Fact '{key}' deleted."}
            print(f"[ROUTE EXIT] DELETE /memory?key={key} -> {res}")
            return res
        raise HTTPException(status_code=404, detail=f"Fact '{key}' not found.")
    except Exception as e:
        log_route_exception("DELETE /memory", e)
        handle_error(e, f"FastAPI /memory DELETE failed on key '{key}'")
        return JSONResponse(status_code=500, content={"error": str(e)})

@app.get("/status")
async def get_status():
    """Returns detailed engine status, mode, and capabilities for the UI."""
    try:
        status = core.get_status()
        status["server"] = "ok"
        return status
    except Exception as e:
        log_route_exception("GET /status", e)
        return JSONResponse(status_code=500, content={"error": str(e)})

@app.get("/diagnostics")
async def get_diagnostics():
    """Returns diagnostics and API connection status in a crash-proof format."""
    print("[ROUTE ENTRY] GET /diagnostics")
    res = {
        "server": "ok",
        "gemini": "fail",
        "memory": "fail",
        "commands": "fail",
        "mode": core.mode
    }
    try:
        status = core.get_status()
        res.update(status)
    except Exception:
        pass
    try:
        if core and core.chat:
            res["gemini"] = "ok"
    except Exception as e:
        log_route_exception("GET /diagnostics (Gemini check)", e)
        
    try:
        load_long_term_memory()
        res["memory"] = "ok"
    except Exception as e:
        log_route_exception("GET /diagnostics (Memory check)", e)
        
    try:
        cmd_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "commands")
        if os.path.exists(cmd_dir) and os.path.isdir(cmd_dir):
            res["commands"] = "ok"
    except Exception as e:
        log_route_exception("GET /diagnostics (Commands check)", e)
        
    print(f"[ROUTE EXIT] GET /diagnostics -> {res}")
    return res

@app.get("/commands")
async def get_commands():
    """Returns list of loaded modular command sub-modules."""
    print("[ROUTE ENTRY] GET /commands")
    try:
        cmd_modules = []
        cmd_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "commands")
        if os.path.exists(cmd_dir) and os.path.isdir(cmd_dir):
            cmd_modules = [f.replace(".py", "") for f in os.listdir(cmd_dir) if f.endswith(".py") and not f.startswith("__")]
        res = {"loaded_commands": cmd_modules}
        print(f"[ROUTE EXIT] GET /commands -> {res}")
        return res
    except Exception as e:
        log_route_exception("GET /commands", e)
        return JSONResponse(status_code=500, content={"error": str(e)})

@app.post("/focus/start")
async def start_focus(payload: FocusStartRequest):
    """Starts a focus productivity session, blocking distracting websites and starting the timer."""
    print(f"[ROUTE ENTRY] POST /focus/start -> duration: {payload.duration_minutes} mins")
    try:
        status = start_focus_session(payload.duration_minutes, payload.block_websites)
        print(f"[ROUTE EXIT] POST /focus/start -> {status}")
        return status
    except Exception as e:
        log_route_exception("POST /focus/start", e)
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/focus/stop")
async def stop_focus():
    """Manually stops the active focus session, restoring blocked websites."""
    print("[ROUTE ENTRY] POST /focus/stop")
    try:
        status = stop_focus_session()
        print(f"[ROUTE EXIT] POST /focus/stop -> {status}")
        return status
    except Exception as e:
        log_route_exception("POST /focus/stop", e)
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/focus/status")
async def focus_status():
    """Gets current status and remaining duration of the active focus session."""
    try:
        status = get_focus_status()
        return status
    except Exception as e:
        log_route_exception("GET /focus/status", e)
        raise HTTPException(status_code=500, detail=str(e))


# =====================================================================
# VISUALIZATION DATA ENDPOINT
# =====================================================================

_last_sys_stats = {"cpu": "--", "ram": "--", "battery": "--", "time": 0}

def get_live_sys_stats():
    global _last_sys_stats
    now = time.time()
    if now - _last_sys_stats["time"] < 10:
        return _last_sys_stats
        
    cpu = "--"
    ram = "--"
    battery = "--"
    
    try:
        import subprocess, re
        out = subprocess.check_output("wmic cpu get loadpercentage", shell=True, timeout=2).decode().strip()
        match = re.search(r'\d+', out)
        if match:
            cpu = f"{match.group()}%"
    except Exception:
        pass
        
    try:
        from commands.system import _wmic_ram
        used_pct, total_gb = _wmic_ram()
        if used_pct is not None:
            ram = f"{used_pct}% ({total_gb}GB)"
    except Exception:
        pass
        
    try:
        from commands.system import _wmic_battery
        charge, charging = _wmic_battery()
        if charge is not None:
            status = "Charging" if charging else "Discharging"
            battery = f"{charge}% ({status})"
        else:
            battery = "Desktop"
    except Exception:
        pass
        
    _last_sys_stats = {"cpu": cpu, "ram": ram, "battery": battery, "time": now}
    return _last_sys_stats


@app.get("/viz-data")
async def get_viz_data():
    """
    Returns real-time data for the visualization panel in the frontend UI.
    Includes uptime, session stats, memory info, TTS cache size, response times, system vitals.
    """
    global _SERVER_START_TIME, _SESSION_MESSAGE_COUNT, _RESPONSE_TIMES
    try:
        # Uptime
        uptime_seconds = int(time.time() - _SERVER_START_TIME)

        # Memory stats
        lt_mem = {}
        pending = []
        memory_facts_count = 0
        pending_count = 0
        try:
            lt_mem = load_long_term_memory()
            facts = lt_mem.get("user_facts", {})
            memory_facts_count = len([v for v in facts.values() if v and str(v).strip()])
            pending = get_active_pending()
            pending_count = len(pending) if isinstance(pending, list) else (1 if pending else 0)
        except Exception:
            pass

        # TTS cache size
        tts_cache_count = 0
        try:
            cache_dir = tts.cache_dir
            if os.path.exists(cache_dir):
                tts_cache_count = len([f for f in os.listdir(cache_dir) if f.endswith(".mp3")])
        except Exception:
            pass

        # Gemini status
        gemini_status = "ok" if (core and core.chat) else "fail"

        # Focus session info
        focus_info = {"active": False}
        try:
            focus_info = get_focus_status()
        except Exception:
            pass

        # Response times (last 10)
        recent_times = _RESPONSE_TIMES[-10:] if _RESPONSE_TIMES else []
        avg_response_ms = int(sum(recent_times) / len(recent_times)) if recent_times else 0

        # Live system vitals
        vitals = get_live_sys_stats()

        return {
            "uptime_seconds": uptime_seconds,
            "mode": core.mode,
            "gemini_status": gemini_status,
            "tts_voice": tts.voice_id,
            "tts_cache_count": tts_cache_count,
            "memory_facts_count": memory_facts_count,
            "pending_count": pending_count,
            "session_messages": _SESSION_MESSAGE_COUNT,
            "response_times_ms": recent_times,
            "avg_response_ms": avg_response_ms,
            "focus": focus_info,
            "cpu": vitals["cpu"],
            "ram": vitals["ram"],
            "battery": vitals["battery"]
        }
    except Exception as e:
        log_route_exception("GET /viz-data", e)
        return JSONResponse(status_code=500, content={"error": str(e)})



# =====================================================================
# REMINDERS & NOTES ENDPOINTS
# =====================================================================

@app.get("/reminders")
async def get_reminders_endpoint():
    try:
        from core.reminders import get_active_reminders
        return get_active_reminders()
    except Exception as e:
        log_route_exception("GET /reminders", e)
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/reminders")
async def create_reminder_endpoint(payload: ReminderRequest):
    try:
        from core.reminders import add_relative_reminder, add_reminder
        if payload.due_time:
            reminder = add_reminder(payload.text, payload.due_time)
        else:
            reminder = add_relative_reminder(payload.text, minutes=payload.minutes_from_now)
        if not reminder:
            raise HTTPException(status_code=400, detail="Could not create reminder")
        return {"status": "success", "reminder": reminder}
    except Exception as e:
        log_route_exception("POST /reminders", e)
        raise HTTPException(status_code=500, detail=str(e))

@app.delete("/reminders/{reminder_id}")
async def delete_reminder_endpoint(reminder_id: str):
    try:
        from core.reminders import delete_reminder
        success = delete_reminder(reminder_id)
        if not success:
            raise HTTPException(status_code=404, detail="Reminder not found")
        return {"status": "success", "detail": f"Reminder {reminder_id} deleted"}
    except Exception as e:
        log_route_exception("DELETE /reminders", e)
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/reminders/due")
async def get_due_reminders_endpoint():
    try:
        from core.reminders import get_due_reminders
        due = get_due_reminders()
        return {"due": due}
    except Exception as e:
        log_route_exception("GET /reminders/due", e)
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/notes")
async def get_notes_endpoint():
    try:
        from core.notes import get_all_notes
        return get_all_notes()
    except Exception as e:
        log_route_exception("GET /notes", e)
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/notes")
async def create_note_endpoint(payload: NoteRequest):
    try:
        from core.notes import add_note
        note = add_note(payload.text)
        if not note:
            raise HTTPException(status_code=400, detail="Could not create note")
        return {"status": "success", "note": note}
    except Exception as e:
        log_route_exception("POST /notes", e)
        raise HTTPException(status_code=500, detail=str(e))

@app.delete("/notes/{note_id}")
async def delete_note_endpoint(note_id: str):
    try:
        from core.notes import delete_note
        success = delete_note(note_id)
        if not success:
            raise HTTPException(status_code=404, detail="Note not found")
        return {"status": "success", "detail": f"Note {note_id} deleted"}
    except Exception as e:
        log_route_exception("DELETE /notes", e)
        raise HTTPException(status_code=500, detail=str(e))

# =====================================================================
# PROACTIVE ASSISTANCE ENDPOINTS
# =====================================================================

@app.get("/proactive/notifications")
async def get_proactive_notifications():
    """Returns pending proactive notifications for the UI."""
    try:
        notifications = get_pending_notifications()
        return {"notifications": notifications, "count": len(notifications)}
    except Exception as e:
        log_route_exception("GET /proactive/notifications", e)
        return {"notifications": [], "count": 0}

@app.post("/proactive/dismiss")
async def dismiss_proactive_notification(notif_id: str = Body(..., embed=True)):
    """Dismiss a proactive notification by ID."""
    try:
        success = proactive_dismiss(notif_id)
        if not success:
            raise HTTPException(status_code=404, detail="Notification not found")
        return {"status": "success"}
    except HTTPException:
        raise
    except Exception as e:
        log_route_exception("POST /proactive/dismiss", e)
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/proactive/settings")
async def get_proactive_settings():
    """Returns current proactive engine settings."""
    try:
        return proactive_settings()
    except Exception as e:
        log_route_exception("GET /proactive/settings", e)
        return {"error": str(e)}


def _get_local_ip() -> str:
    import socket
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


@app.get("/network-info")
async def get_network_info():
    """LAN IP + mobile URL for phone control (same WiFi)."""
    ip = _get_local_ip()
    port = 8000
    mobile_url = f"http://{ip}:{port}/"
    return {
        "local_ip": ip,
        "port": port,
        "mobile_url": mobile_url,
        "localhost_url": "http://localhost:8000/",
        "instructions_hinglish": (
            "Laptop speaker kharab ho to phone se chalao: same WiFi pe mobile_url kholo. "
            "Phone ke mic se bolo, jawab phone speaker se suno. Laptop sirf server chalata hai."
        ),
    }


@app.get("/camera/diagnostics")
async def get_camera_diagnostics():
    """Windows webcam hardware/driver diagnostic (Jarvis vision uses desktop screenshot, not webcam)."""
    try:
        from core.camera_diagnostic import run_full_diagnostic
        return run_full_diagnostic()
    except Exception as e:
        log_route_exception("GET /camera/diagnostics", e)
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/manifest.json")
async def serve_manifest():
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "manifest.json")
    if not os.path.exists(path):
        raise HTTPException(status_code=404, detail="manifest.json not found")
    return FileResponse(path, media_type="application/manifest+json")


@app.get("/sw.js")
async def serve_service_worker():
    """Minimal PWA service worker for installable mobile home screen."""
    js = (
        "self.addEventListener('install', e => self.skipWaiting());"
        "self.addEventListener('activate', e => self.clients.claim());"
        "self.addEventListener('fetch', e => e.respondWith(fetch(e.request)));"
    )
    return HTMLResponse(js, media_type="application/javascript")


# Global cache for latest news
_CACHED_NEWS = []
_LAST_NEWS_FETCH_TIME = 0

@app.get("/news/latest")
async def get_latest_news():
    """
    Fetches and parses top 3 headlines from Serper.dev Google News.
    Saves/caches them for 2 hours to avoid spamming the API key.
    """
    global _CACHED_NEWS, _LAST_NEWS_FETCH_TIME
    now = time.time()
    
    # Cache for 2 hours (7200 seconds)
    if _CACHED_NEWS and (now - _LAST_NEWS_FETCH_TIME < 7200):
        return _CACHED_NEWS

    serper_key = os.getenv("SERPER_API_KEY")
    if not serper_key:
        return [{"title": "No Serper API key configured.", "time": "Error"}]

    try:
        import urllib.request
        import json
        url = "https://google.serper.dev/news"
        payload = json.dumps({"q": "technology artificial intelligence", "num": 5})
        headers = {
            'X-API-KEY': serper_key,
            'Content-Type': 'application/json'
        }
        req = urllib.request.Request(url, data=payload.encode('utf-8'), headers=headers, method='POST')
        with urllib.request.urlopen(req, timeout=10) as response:
            res_data = json.loads(response.read().decode('utf-8'))
            
        headlines = []
        for item in res_data.get("news", [])[:3]:
            title = item.get("title", "")
            date = item.get("date", "Just now")
            source = item.get("source", "Tech News")
            # Clean title
            title = title.replace('"', '').strip()
            if title:
                headlines.append({
                    "title": title,
                    "time": f"{source} · {date}"
                })
                
        if not headlines:
            headlines = [{"title": "No fresh news found at the moment.", "time": "1h ago"}]
            
        _CACHED_NEWS = headlines
        _LAST_NEWS_FETCH_TIME = now
        return headlines
    except Exception as e:
        print(f"[SERVER NEWS] Failed to fetch news: {e}")
        return [{"title": "Could not connect to news source.", "time": "Error"}]


@app.get("/calendar/events")
async def get_calendar_events_endpoint():
    """
    Fetches upcoming events for today from Google Calendar API.
    """
    from datetime import datetime, timedelta, timezone
    try:
        from core.google_services import get_calendar_events
        tz_ist = timezone(timedelta(hours=5, minutes=30))
        now = datetime.now(tz_ist)
        end = now + timedelta(days=30)
        events = get_calendar_events(start_time_iso=now.isoformat(), end_time_iso=end.isoformat())
        if not events:
            return []
            
        formatted_events = []
        for e in events[:5]:
            summary = e.get("summary", "No Title")
            start = e.get("start", {})
            dateTime = start.get("dateTime")
            
            if dateTime:
                try:
                    dt = datetime.fromisoformat(dateTime)
                    time_str = dt.strftime("%I:%M %p")
                    day_str = dt.strftime("%A")
                    
                    today = datetime.now().date()
                    event_date = dt.date()
                    if event_date == today:
                        day_str = "Today"
                    elif event_date == today + timedelta(days=1):
                        day_str = "Tomorrow"
                    else:
                        day_str = dt.strftime("%B %d")
                        
                    formatted_events.append({
                        "summary": summary,
                        "time": f"{day_str}, {time_str}"
                    })
                except Exception:
                    formatted_events.append({
                        "summary": summary,
                        "time": dateTime
                    })
            else:
                formatted_events.append({
                    "summary": summary,
                    "time": "All Day"
                })
        return formatted_events
    except Exception as e:
        print(f"[SERVER CALENDAR] Failed to get events: {e}")
        return []


@app.get("/weather")
async def get_weather_endpoint():
    """
    Fetches weather from wttr.in and returns structured info.
    """
    try:
        from router.intent_router import _get_weather_text
        text = _get_weather_text()
        if not text:
            return {"temp": "28°C", "condition": "Sunny", "location": "New Delhi, IN"}
            
        parts = text.split("+")
        condition = parts[0].strip() if parts else "Clear"
        temp = f"+{parts[1].strip()}" if len(parts) > 1 else "28°C"
        if temp.startswith("++"):
            temp = temp[1:]
        if not temp.endswith("°C") and not temp.endswith("°F") and not temp.endswith("C"):
            temp += "°C"
            
        return {
            "temp": temp,
            "condition": condition,
            "location": "New Delhi, IN"
        }
    except Exception:
        return {"temp": "28°C", "condition": "Sunny", "location": "New Delhi, IN"}


if __name__ == "__main__":
    import uvicorn
    # Clean temp files on boot
    if os.path.exists(TEMP_DIR):
        try:
            shutil.rmtree(TEMP_DIR)
            os.makedirs(TEMP_DIR, exist_ok=True)
        except Exception:
            pass
    print("[SERVER] Starting FastAPI server. Local: http://localhost:8000 | Network: http://0.0.0.0:8000")
    uvicorn.run("server:app", host="0.0.0.0", port=8000, reload=False)

# =====================================================================
# === PC CONTROL ENDPOINTS ===
# =====================================================================

class PCAopRequest(BaseModel):
    app: str

@app.post("/pc/open-app")
async def pc_open_app(req: PCAopRequest):
    import subprocess
    app_map = {
        "spotify": "start spotify:",
        "chrome": "start chrome",
        "vscode": "code",
        "vs code": "code",
        "notepad": "start notepad",
        "explorer": "start explorer",
        "file explorer": "start explorer",
        "task manager": "start taskmgr",
        "calculator": "start calc",
        "terminal": "start cmd",
        "cmd": "start cmd",
    }
    app_key = req.app.lower().strip()
    cmd = app_map.get(app_key, f"start {req.app}")
    
    try:
        subprocess.Popen(cmd, shell=True)
        return {"success": True, "message": f"{req.app.capitalize()} opened successfully"}
    except Exception as e:
        return {"success": False, "error": str(e)}

class PCVolumeRequest(BaseModel):
    action: str
    level: int = 50

@app.post("/pc/volume")
async def pc_volume(req: PCVolumeRequest):
    try:
        from ctypes import cast, POINTER
        from comtypes import CLSCTX_ALL
        from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
        
        devices = AudioUtilities.GetSpeakers()
        interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
        volume = cast(interface, POINTER(IAudioEndpointVolume))
        
        if req.action == "mute":
            volume.SetMute(1, None)
            return {"success": True, "message": "System muted"}
        elif req.action == "unmute":
            volume.SetMute(0, None)
            return {"success": True, "message": "System unmuted"}
        elif req.action == "set":
            level = max(0, min(100, req.level))
            volume.SetMasterVolumeLevelScalar(level / 100.0, None)
            return {"success": True, "message": f"Volume set to {level}%"}
        else:
            return {"success": False, "error": "Invalid action"}
            
    except ImportError:
        return {"success": False, "error": "Volume control is only supported on Windows with pycaw installed."}
    except Exception as e:
        return {"success": False, "error": str(e)}

@app.post("/pc/lock")
async def pc_lock():
    try:
        import ctypes
        ctypes.windll.user32.LockWorkStation()
        return {"success": True, "message": "Screen locked"}
    except Exception as e:
        return {"success": False, "error": str(e)}

class PCSleepShutdownRequest(BaseModel):
    confirm: bool = False

@app.post("/pc/sleep")
async def pc_sleep():
    import subprocess
    try:
        subprocess.Popen(['rundll32.exe', 'powrprof.dll,SetSuspendState', '0', '1', '0'])
        return {"success": True, "message": "PC put to sleep"}
    except Exception as e:
        return {"success": False, "error": str(e)}

@app.post("/pc/shutdown")
async def pc_shutdown(req: PCSleepShutdownRequest):
    if not req.confirm:
        return {"success": False, "error": "Shutdown confirmation required"}
    
    import subprocess
    try:
        subprocess.Popen(['shutdown', '/s', '/t', '10'])
        return {"success": True, "message": "PC shutting down in 10 seconds"}
    except Exception as e:
        return {"success": False, "error": str(e)}

class PCBrightnessRequest(BaseModel):
    level: int = 50

@app.post("/pc/brightness")
async def pc_brightness(req: PCBrightnessRequest):
    try:
        import screen_brightness_control as sbc
        level = max(0, min(100, req.level))
        sbc.set_brightness(level)
        return {"success": True, "message": f"Brightness set to {level}%"}
    except ImportError:
        return {"success": False, "error": "screen-brightness-control library missing."}
    except Exception as e:
        return {"success": False, "error": f"Could not set brightness: {str(e)}"}


async def send_startup_greeting(websocket: WebSocket):
    import asyncio
    from datetime import datetime
    
    # Wait for backend engines (TTS) to be ready — they init in a separate thread
    for _ in range(60):  # wait up to 30 seconds
        if is_backend_ready and tts is not None:
            break
        await asyncio.sleep(0.5)
    
    if not is_backend_ready or tts is None:
        print("[STARTUP] Greeting skipped — TTS engine not ready after 30s")
        return
    
    # Small delay for frontend to fully settle
    await asyncio.sleep(1)
    
    hour = datetime.now().hour
    if hour < 12:
        greeting = "Good morning Master. All systems are online. I am ready to assist you."
    elif hour < 17:
        greeting = "Good afternoon Master. All systems are online. I am ready to assist you."
    else:
        greeting = "Good evening Master. All systems are online. I am ready to assist you."
    
    try:
        greeting_path = os.path.join(TEMP_DIR, "startup_greeting.mp3")
        print(f"[STARTUP] Generating greeting audio: {greeting}")
        success = await tts.async_speak_to_file(greeting, greeting_path)
        if success:
            await websocket.send_json({
                "type": "startup_greeting",
                "audio_url": "/startup-greeting",
                "text": greeting
            })
            print(f"[STARTUP] Greeting sent to client: {greeting}")
        else:
            # Fallback: send text-only so frontend can use speakReply()
            print("[STARTUP] TTS file failed, sending text-only greeting")
            await websocket.send_json({
                "type": "startup_greeting",
                "text": greeting
            })
    except Exception as e:
        print(f"[STARTUP] Greeting failed: {e}")

@app.websocket("/ws/chat")
async def websocket_chat_endpoint(websocket: WebSocket):
    await websocket.accept()
    active_websockets.add(websocket)
    print("[WS] Client connected to /ws/chat")
    
    global startup_greeting_played
    if not startup_greeting_played:
        startup_greeting_played = True
        import asyncio
        asyncio.create_task(send_startup_greeting(websocket))
    
    import asyncio
    async def monitor_wake_word(ws):
        print("[WAKE MONITOR] Started monitoring queue")
        while True:
            try:
                data = await asyncio.wait_for(wake_word_queue.get(), timeout=0.5)
                # FIX 4: Ensure data has 'type' and 'command' fields for frontend
                if isinstance(data, dict):
                    if 'command' in data:
                        data['type'] = 'wake_word'
                        print(f"[WAKE MONITOR] Got command: {data['command']}")
                    elif 'text' in data:
                        data['type'] = 'wake_word'
                        data['command'] = data['text']
                        print(f"[WAKE MONITOR] Got text as command: {data['text']}")
                    else:
                        print(f"[WAKE MONITOR] Got unknown data: {data}")
                        continue
                else:
                    # If it's a string, wrap it
                    data = {'type': 'wake_word', 'command': str(data)}
                    print(f"[WAKE MONITOR] Wrapped string command: {data['command']}")
                print(f"[WAKE MONITOR] Sending to WebSocket: {data}")
                await ws.send_json(data)
                print(f"[WAKE MONITOR] Sent to WebSocket successfully")
            except asyncio.TimeoutError:
                continue
            except Exception as e:
                print(f"[WAKE MONITOR] Error: {e}")
                break
                
    print("[WS] Starting wake word monitor task")
    monitor_task = asyncio.create_task(monitor_wake_word(websocket))
    print("[WS] Wake word monitor task created")

    try:
        while True:
            data = await websocket.receive_text()
            try:
                import json
                payload = json.loads(data)
                message = payload.get("message", "")
            except:
                message = data
                
            print(f"[WS] Received message: {message}")
            if not message:
                continue
                
            update_interaction_time()
            
            try:
                await core.process_query_stream(message, websocket)
            except Exception as e:
                import traceback
                traceback.print_exc()
                import json
                await websocket.send_text(json.dumps({"type": "error", "message": str(e)}))
                
    except WebSocketDisconnect:
        print("[WS] Client disconnected")
    except Exception as e:
        print(f"[WS ERROR] {e}")
    finally:
        monitor_task.cancel()
        active_websockets.discard(websocket)
