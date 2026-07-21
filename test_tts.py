import asyncio
import traceback
import sys

try:
    import edge_tts
except ImportError as e:
    print(f"IMPORT ERROR: {e}")
    sys.exit(1)

async def test():
    try:
        comm = edge_tts.Communicate("Hello", "hi-IN-SwaraNeural")
        await comm.save("test.mp3")
        print("SUCCESS")
    except Exception as e:
        print(f"TTS ERROR: {e}")
        traceback.print_exc()

asyncio.run(test())
