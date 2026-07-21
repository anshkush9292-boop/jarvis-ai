"""
Telegram Bot Integration for Jarvis.
Provides remote access, workstation control, system status, and voice note transcription.
"""
import os
import sys
import time
import requests
import asyncio
import traceback
import subprocess
from dotenv import load_dotenv

# Ensure we load environment variables
load_dotenv()

def is_bot_configured() -> bool:
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    return bool(token and token.strip() and token.strip() != "your_telegram_bot_token")

async def start_telegram_bot():
    if not is_bot_configured():
        print("[TELEGRAM] Bot is not configured (TELEGRAM_BOT_TOKEN missing in .env). Skipping Telegram Bot startup.")
        return

    try:
        from telegram import Update, ReplyKeyboardMarkup, KeyboardButton
        from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes
    except ImportError:
        print("[TELEGRAM ERROR] python-telegram-bot is not installed. Run 'pip install python-telegram-bot'.")
        return

    token = os.getenv("TELEGRAM_BOT_TOKEN")
    allowed_user_id = os.getenv("TELEGRAM_USER_ID")
    if allowed_user_id:
        try:
            allowed_user_id = int(allowed_user_id)
        except ValueError:
            allowed_user_id = None

    print(f"[TELEGRAM] Starting Telegram Bot (Allowed User ID: {allowed_user_id or 'ANY'})")

    # Command: /start
    async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
        user = update.effective_user
        if allowed_user_id and user.id != allowed_user_id:
            await update.message.reply_text("Unauthorized. You are not my Master.")
            return

        buttons = [
            [KeyboardButton("📊 Status"), KeyboardButton("📸 Screenshot")],
            [KeyboardButton("🔒 Lock Workstation")]
        ]
        await update.message.reply_text(
            f"Jarvis Online, Master {user.first_name}! Command?",
            reply_markup=ReplyKeyboardMarkup(buttons, resize_keyboard=True)
        )

    # Command: /status
    async def status(update: Update, context: ContextTypes.DEFAULT_TYPE):
        user = update.effective_user
        if allowed_user_id and user.id != allowed_user_id:
            return

        try:
            res = requests.get("http://127.0.0.1:8000/diagnostics", timeout=5)
            if res.status_code == 200:
                data = res.json()
                msg = (
                    f"📊 *Jarvis Status:*\n"
                    f"- Server: {data.get('server', 'ok')}\n"
                    f"- Mode: {data.get('mode', 'gemini')}\n"
                    f"- Model: {data.get('model', 'N/A')}\n"
                    f"- CPU usage: {data.get('cpu_percent', '?')}%"
                )
            else:
                msg = "Server did not respond with 200."
        except Exception as e:
            msg = f"Failed to fetch status: {e}"

        await update.message.reply_text(msg, parse_mode="Markdown")

    # Command: /screenshot
    async def screenshot(update: Update, context: ContextTypes.DEFAULT_TYPE):
        user = update.effective_user
        if allowed_user_id and user.id != allowed_user_id:
            return

        await update.message.reply_text("Taking screenshot...")
        try:
            from PIL import ImageGrab
            temp_path = "temp_screenshot.png"
            screen = ImageGrab.grab()
            screen.save(temp_path)
            with open(temp_path, 'rb') as photo:
                await update.message.reply_photo(photo=photo, caption="Here is the current screen, Master.")
            os.remove(temp_path)
        except Exception as e:
            await update.message.reply_text(f"Failed to take screenshot: {e}")

    # Command: /lock
    async def lock_pc(update: Update, context: ContextTypes.DEFAULT_TYPE):
        user = update.effective_user
        if allowed_user_id and user.id != allowed_user_id:
            return

        await update.message.reply_text("Locking workstation, Master...")
        try:
            import ctypes
            ctypes.windll.user32.LockWorkStation()
            await update.message.reply_text("Workstation locked successfully.")
        except Exception as e:
            await update.message.reply_text(f"Failed to lock workstation: {e}")

    # Message handler: Chatting with Jarvis
    async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
        user = update.effective_user
        if allowed_user_id and user.id != allowed_user_id:
            return

        user_text = update.message.text
        if user_text in ["📊 Status", "Status"]:
            await status(update, context)
            return
        elif user_text in ["📸 Screenshot", "Screenshot"]:
            await screenshot(update, context)
            return
        elif user_text in ["🔒 Lock Workstation", "Lock Workstation"]:
            await lock_pc(update, context)
            return

        # Continuous typing indicator background task
        async def keep_typing():
            while True:
                try:
                    await context.bot.send_chat_action(chat_id=update.effective_chat.id, action="typing")
                    await asyncio.sleep(4)
                except asyncio.CancelledError:
                    break
                except Exception:
                    break

        typing_task = asyncio.create_task(keep_typing())

        # Forward text to Jarvis FastAPI server asynchronously via httpx
        try:
            import httpx
            async with httpx.AsyncClient() as client:
                res = await client.post("http://127.0.0.1:8000/chat", json={"message": user_text}, timeout=30.0)
                
            if res.status_code == 200:
                reply = res.json().get("reply", "No reply received.")
                await update.message.reply_text(reply)
            else:
                await update.message.reply_text(f"Server error: HTTP {res.status_code}")
        except Exception as e:
            await update.message.reply_text(f"Failed to connect to Jarvis server: {e}")
        finally:
            typing_task.cancel()

    # Handle voice notes!
    async def handle_voice(update: Update, context: ContextTypes.DEFAULT_TYPE):
        user = update.effective_user
        if allowed_user_id and user.id != allowed_user_id:
            return

        # Continuous typing indicator background task
        async def keep_typing():
            while True:
                try:
                    await context.bot.send_chat_action(chat_id=update.effective_chat.id, action="typing")
                    await asyncio.sleep(4)
                except asyncio.CancelledError:
                    break
                except Exception:
                    break

        typing_task = asyncio.create_task(keep_typing())

        try:
            voice_file = await context.bot.get_file(update.message.voice.file_id)
            temp_ogg = "temp_voice.ogg"
            await voice_file.download_to_drive(temp_ogg)

            temp_wav = "temp_voice.wav"
            # Fast FFmpeg conversion
            subprocess.run(f"ffmpeg -y -i {temp_ogg} {temp_wav}", shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            
            if os.path.exists(temp_wav):
                import httpx
                async with httpx.AsyncClient() as client:
                    with open(temp_wav, "rb") as f:
                        files = {"file": (os.path.basename(temp_wav), f, "audio/wav")}
                        res = await client.post("http://127.0.0.1:8000/listen", files=files, timeout=30.0)
                
                if res.status_code == 200:
                    transcription = res.json().get("transcription", "")
                    reply = res.json().get("reply", "")
                    await update.message.reply_text(f"🗣️ *You said:* {transcription}\n\n🤖 *Jarvis:* {reply}", parse_mode="Markdown")
                else:
                    await update.message.reply_text(f"Voice processing failed on server: HTTP {res.status_code}")
            else:
                await update.message.reply_text("Error converting voice file. Make sure ffmpeg is installed.")

            # Clean up files
            for f in [temp_ogg, temp_wav]:
                if os.path.exists(f):
                    os.remove(f)

        except Exception as e:
            await update.message.reply_text(f"Voice note processing failed: {e}")
        finally:
            typing_task.cancel()

    try:
        application = Application.builder().token(token).build()
        application.add_handler(CommandHandler("start", start))
        application.add_handler(CommandHandler("status", status))
        application.add_handler(CommandHandler("screenshot", screenshot))
        application.add_handler(CommandHandler("lock", lock_pc))
        application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
        application.add_handler(MessageHandler(filters.VOICE, handle_voice))

        await application.initialize()
        await application.start()
        await application.updater.start_polling()
        print("[TELEGRAM] Telegram Bot successfully started and polling.")
    except Exception as e:
        print(f"[TELEGRAM ERROR] Failed to start bot: {e}")
        traceback.print_exc()

if __name__ == "__main__":
    # If run directly
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    loop.run_until_complete(start_telegram_bot())
    loop.run_forever()
