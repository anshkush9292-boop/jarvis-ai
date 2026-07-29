"""
Gemini Live Audio — Real-time bidirectional audio streaming.
Provides near-instant voice response using Gemini's native audio WebSocket.
"""
import asyncio
import base64
import traceback


SAMPLE_RATE = 16000
CHUNK_SIZE = 1024


class GeminiLiveAudio:
    def __init__(self, api_key, on_response_callback):
        self.api_key = api_key
        self.on_response = on_response_callback
        self.is_running = False
        self.session = None
        self._task = None

        # Lazy-init client so import errors are caught cleanly
        try:
            from google import genai
            self.client = genai.Client(
                api_key=api_key,
                http_options={"api_version": "v1alpha"}
            )
            self._genai_available = True
        except ImportError:
            print("[LIVE AUDIO] google-genai package not installed. Run: pip install google-genai")
            self.client = None
            self._genai_available = False
        except Exception as e:
            print(f"[LIVE AUDIO] Client init error: {e}")
            self.client = None
            self._genai_available = False

    async def start_session(self):
        """Start the live audio session. This is a long-running coroutine
        that should be wrapped in asyncio.create_task() — never awaited
        directly from an HTTP endpoint."""
        if not self._genai_available or not self.client:
            raise RuntimeError("google-genai not available or client init failed")

        try:
            import pyaudio  # noqa: F401 — verify pyaudio is installed
        except ImportError:
            raise RuntimeError("pyaudio not installed. Run: pip install pyaudio")

        self.is_running = True
        print("[LIVE AUDIO] Connecting to Gemini Live API...")

        try:
            config = {
                "response_modalities": ["TEXT"],
                "system_instruction": (
                    "You are Jarvis, an advanced AI assistant built by Anshuman. "
                    "Respond naturally in Hinglish. Address the user as 'Master'. "
                    "Keep responses concise for voice. Do not use emojis or markdown."
                ),
            }

            async with self.client.aio.live.connect(
                model="gemini-2.5-flash-preview-native-audio",
                config=config,
            ) as session:
                self.session = session
                print("[LIVE AUDIO] Connected successfully!")

                audio_task = asyncio.create_task(self._stream_audio(session))
                response_task = asyncio.create_task(self._receive_responses(session))

                await asyncio.gather(audio_task, response_task)

        except Exception as e:
            error_name = type(e).__name__
            print(f"[LIVE AUDIO ERROR] {error_name}: {e}")
            traceback.print_exc()
            self.is_running = False
            raise

    # ── internal helpers ──────────────────────────────────────────────

    async def _stream_audio(self, session):
        """Read mic audio in a thread and send chunks to Gemini."""
        import pyaudio

        p = pyaudio.PyAudio()
        stream = p.open(
            format=pyaudio.paInt16,
            channels=1,
            rate=SAMPLE_RATE,
            input=True,
            frames_per_buffer=CHUNK_SIZE,
        )

        try:
            while self.is_running:
                # Read in executor so we don't block the event loop
                audio_chunk = await asyncio.get_event_loop().run_in_executor(
                    None, lambda: stream.read(CHUNK_SIZE, exception_on_overflow=False)
                )
                audio_b64 = base64.b64encode(audio_chunk).decode()
                await session.send({
                    "realtime_input": {
                        "media_chunks": [{
                            "data": audio_b64,
                            "mime_type": f"audio/pcm;rate={SAMPLE_RATE}",
                        }]
                    }
                })
                await asyncio.sleep(0.01)
        except Exception as e:
            print(f"[LIVE AUDIO] Audio stream error: {e}")
        finally:
            stream.stop_stream()
            stream.close()
            p.terminate()

    async def _receive_responses(self, session):
        """Listen for text responses from Gemini Live."""
        try:
            async for response in session:
                if not self.is_running:
                    break
                if response.text:
                    print(f"[LIVE AUDIO] Response: {response.text[:100]}")
                    if self.on_response:
                        await self.on_response(response.text)
        except Exception as e:
            print(f"[LIVE AUDIO] Response listener error: {e}")

    async def stop(self):
        """Stop the live audio session."""
        print("[LIVE AUDIO] Stopping session...")
        self.is_running = False
        self.session = None
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        print("[LIVE AUDIO] Session stopped")
