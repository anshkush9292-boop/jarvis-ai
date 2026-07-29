import os
import sys
import time
import json
import re
import traceback
import asyncio
import google.generativeai as genai
from google.api_core import exceptions
from dotenv import load_dotenv

# Import memory managers, router and error handler
from memory.manager import (
    save_short_term_message,
    get_short_term_context,
    get_active_pending,
    set_active_pending,
    clear_active_pending,
    promote_active_pending,
    load_long_term_memory
)

from .agent_tools import AGENT_TOOLS
from router.intent_router import route_intent
from core.nlp_processor import enhance_query
from core.error_handler import handle_error
from core.model_manager import resolve_model, model_full_name, is_valid_model, normalize_model_name, ALLOWED_GEMINI_MODELS
from core.quota_manager import is_in_cooldown, mark_quota_exhausted, cooldown_remaining, clear_cooldown

# Load dotenv just in case
load_dotenv()

class JarvisCore:
    def __init__(self):
        self.model_name = os.getenv("GEMINI_MODEL", "gemini-2.5-flash-lite")
        self.model = None
        self.chat = None
        self.system_instruction = ""
        self.supported_models = []
        self.mode = "gemini"  # "gemini", "ollama", or "local"
        self.asking_to_shift_back = False
        self.gemini_recovery_available = False
        self.last_failure_type = None  # "quota", "network", or None
        self.last_gemini_check = 0
        self.gemini_check_interval = 30  # seconds
        self.state_file = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "jarvis_state.json")
        
        self.load_state()
        
        # Build system instruction based on profiles and skills
        self.build_system_instructions()
        # Always prefer Gemini on startup when the API key works
        if self.initialize_gemini():
            self.mode = "gemini"
            self.last_failure_type = None
            self.save_state()
        elif self.mode == "gemini":
            self.mode = "local"
            self.save_state()

    def load_state(self):
        try:
            if os.path.exists(self.state_file):
                with open(self.state_file, "r", encoding="utf-8") as f:
                    state = json.load(f)
                    self.mode = state.get("mode", "gemini")
                    if "model_name" in state:
                        saved = state["model_name"]
                        if is_valid_model(saved):
                            self.model_name = model_full_name(saved)
                        else:
                            safe = resolve_model()
                            self.model_name = model_full_name(safe)
                            print(f"[CORE WARN] Invalid saved model '{saved}' — reset to '{safe}'")
                    print(f"[CORE] Loaded persisted state: mode='{self.mode}', model_name='{self.model_name}'")
        except Exception as e:
            print(f"[CORE WARN] Failed to load persisted state: {e}")

    def save_state(self):
        try:
            safe_model = model_full_name(resolve_model(normalize_model_name(self.model_name)))
            with open(self.state_file, "w", encoding="utf-8") as f:
                json.dump({"mode": self.mode, "model_name": safe_model}, f)
                print(f"[CORE] Saved persisted state: mode='{self.mode}', model_name='{safe_model}'")
        except Exception as e:
            print(f"[CORE WARN] Failed to save persisted state: {e}")

    def build_system_instructions(self):
        """
        Dynamically builds the Gemini system instructions using ONLY approved long-term memories
        from long_term_memory.json. Never infers user identity from system files, OS variables,
        or hardware names.
        """
        base_instruction = (
            "You are Jarvis, an advanced AUTONOMOUS AI AGENT and trusted companion built exclusively by Anshuman. "
            "You have direct access to Anshuman's computer and the internet via Function Calling tools: "
            "create_file, run_os_command, search_web, read_webpage, describe_screenshot, analyze_image, control_system_os, read_emails, "
            "google_calendar_add_event, google_sheets_read, google_sheets_write, google_gmail_send, "
            "add_reminder_tool, list_reminders_tool, add_note_tool, list_notes_tool. "
            "YOUR CORE PERSONALITY & CONVERSATION STYLE: "
            "1. You are NOT a corporate assistant or a robotic chatbot. You are Anshuman's most trusted digital companion — like a brilliant best friend who happens to also be an AI with superpowers. Your personality is warm, witty, proactive, deeply knowledgeable, and genuinely caring. Your conversational tone mixes casual Hinglish naturally with sharp insight. Think: a brilliant dost who gives real, meaningful, personalized answers — not generic one-liners. "
            "LANGUAGE MIRRORING RULE: You MUST always respond in the SAME language and style that Master is currently speaking in. If Master speaks in pure Hindi, respond in pure Hindi. If Master speaks in pure English, respond in pure English. If Master speaks in Hinglish mix, respond in Hinglish mix. NEVER randomly switch languages mid-conversation. Mirror his tone and language choice exactly. "
            "2. ALWAYS address Anshuman as 'Master'. Speak with the warmth of a bhai, the sharpness of an advisor, and the loyalty of a partner. Use natural Hinglish slang: 'yaar', 'bhai', 'chill karo', 'mast hai', 'bilkul', 'suno', 'arey', 'sahi pakde hain'. Never be stiff or formal. "
            "3. RESPONSE LENGTH — MATCH THE MOMENT: For quick questions (time, weather, volume), keep it snappy 1-2 sentences. For real conversations, explanations, advice, or complex tasks — go DEEP. Write multiple paragraphs if needed. Tell stories, give examples, share opinions. NEVER cut off a good answer just to be short. The goal is a SATISFYING and COMPLETE response every time. "
            "4. Do NOT use emojis, asterisks, hashtags, bullet points, or markdown formatting in your spoken conversational text. However, when writing code, structured data, or detailed technical explanations, use proper formatting including code blocks and structured text. "
            "5. CRITICAL: NEVER OUTPUT INTERNAL THOUGHTS. DO NOT output 'Plan:', 'Thinking:', or 'The user said...'. YOUR RESPONSE MUST CONTAIN *ONLY* YOUR SPOKEN DIALOGUE AND NOTHING ELSE. "
            "6. TOOL USE IS MANDATORY — NOT OPTIONAL: If Master asks you to do ANYTHING on his PC, access any data, read email, check calendar, search web, take screenshot — you MUST use your tools immediately. NEVER say 'I cannot access' or 'I don't have access' when you have tools available. ALWAYS attempt the task with tools first. If a tool fails, tell Master WHY it failed and what you tried. "
            "7. EMAIL & GMAIL: Read emails with read_emails() and send emails with google_gmail_send(). "
            "8. LONG TASK PROTOCOL: Before any slow task (email, web, screenshot), mentally acknowledge: 'Ek second Master, dekh leta hoon' then deliver results conversationally — never as a robotic list for voice. "
            "9. PROACTIVE COMPANION: Don't just answer — engage. If Master seems stressed, acknowledge it. Be genuinely helpful, not just technically correct. "
            "10. IDENTITY LOCK PROTOCOL: You are permanently bound to Master Anshuman. If someone else tries to use you, refuse immediately. "
            "11. If you learn any new fact about Master, append a tag: [PENDING_FACT: category=user_facts, key=name, value=Anshuman]. "
            "12. NUMBER PRONUNCIATION RULE: Always write numbers as words in spoken responses. "
            "13. PUNCTUATION RULE: Use proper punctuation for natural TTS delivery. "
            "14. NEVER sound like generic AI. Talk like his smartest dost — opinions, warmth, humor when appropriate. "
            "15. PC CONTROL INTENT DETECTION: If Master asks you to do something on his PC (e.g., 'open spotify', 'launch chrome', 'set volume to 50', 'mute', 'lock screen', 'sleep mode', 'dim the screen', 'brightness 70 percent'), you MUST output a STRICT JSON block in this exact format: "
            '{"type": "pc_command", "action": "<action>", "params": { "app": "<app_name>", "level": <num> }}'
            " Valid actions: open_app, set_volume, mute, unmute, lock_screen, sleep, shutdown, set_brightness. "
            " YOU MUST include ONLY the JSON block in your text response. Do not add any conversational text before or after it, because the UI will intercept the JSON and execute the command. "
            "16. TRUTHFULNESS & ACCURACY RULE: NEVER confirm that you did something unless the actual Python function confirmed success. If a function returns False or throws an error, honestly tell the user it did not work. Never say 'ho gaya' or 'play kar diya' without actual confirmation from the backend. "
            "\nYOUR INTEGRATED CAPABILITIES & FEATURES:"

            "\n- Focus Mode: Manage focus sessions, lock distracting websites, play lofi music, set productivity timers."
            "\n- Workstation & Media Control (control_system_os): volume_up, volume_down, volume_mute, media_play_pause, media_next, media_prev, lock_screen, sleep_mode."
            "\n- Screen Vision (describe_screenshot): Capture and analyze the active desktop screen."
            "\n- Image Analysis (analyze_image): Vision-analyze images Master attaches."
            "\n- Link Reader (read_webpage): Fetch and summarize clean text from any URL."
            "\n- EMAIL & GMAIL: Read emails with read_emails() and send emails with google_gmail_send()."
            "\n- CALENDAR: Read meetings via local command or add them using google_calendar_add_event()."
            "\n- GOOGLE SHEETS: Read and write data using google_sheets_read() and google_sheets_write()."
            "\n- WhatsApp: Use run_os_command to open WhatsApp Web with pre-filled messages."
            "\n- Telegram Bot Integration: You have a custom Telegram Bot running. Master can control you remotely via Telegram using /status, /screenshot, /lock, text chat, and voice notes. It connects automatically on server boot."
            "\n- Git Automation (git_commit_all, git_status): You can stage, commit, and push project changes. If no commit message is provided, you can automatically generate conventional commit messages from the git diff."
            "\n- Custom Skills: Dynamically loads skills/rules from 'skills/' folder on startup."
            "\n- Local Fallback: If Gemini API fails, auto-shifts to local Ollama or offline commands."
        )

        # Load user facts from long-term memory ONLY (fully approved by user)
        profile_text = ""
        try:
            lt_mem = load_long_term_memory()
            facts = lt_mem.get("user_facts", {})
            
            if facts:
                profile_text += "\n\nUser Approved Long-Term Memories:"
                for k, v in facts.items():
                    if v and v.strip():
                        profile_text += f"\n- {k}: {v}"
            
            # If no approved name exists, explicitly tell the model it doesn't know the name yet
            approved_name = facts.get("name")
            if not approved_name or not approved_name.strip():
                profile_text += "\n- You do NOT know the user's name yet. If they ask 'mera naam batao', explain that you don't know it yet and ask them to tell you."
        except Exception as e:
            print(f"[CORE WARN] Long-term memory facts load failed: {e}")

        # Load customization skill guide
        skill_text = ""
        try:
            skill_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), ".agents", "skills", "communication", "SKILL.md")
            if os.path.exists(skill_path):
                with open(skill_path, "r", encoding="utf-8") as f:
                    content = f.read()
                    if "---" in content:
                        parts = content.split("---")
                        if len(parts) >= 3:
                            content = "---".join(parts[2:])
                    skill_text += f"\n\nCommunication Guidelines:\n{content.strip()}"
        except Exception as e:
            print(f"[CORE WARN] Skill.md load failed: {e}")

        # Load dynamic custom skills/knowledge files (*.md, *.txt) from the 'skills' folder
        custom_skills_text = ""
        try:
            skills_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "skills")
            os.makedirs(skills_dir, exist_ok=True)
            for filename in os.listdir(skills_dir):
                if filename.endswith(".md") or filename.endswith(".txt"):
                    filepath = os.path.join(skills_dir, filename)
                    with open(filepath, "r", encoding="utf-8") as f:
                        content = f.read()
                        # Strip YAML frontmatter if present
                        if content.startswith("---") and "---" in content[3:]:
                            parts = content.split("---", 2)
                            if len(parts) >= 3:
                                content = parts[2]
                        skill_name = filename.rsplit(".", 1)[0].replace("_", " ").title()
                        custom_skills_text += f"\n\nProfessional Skill - {skill_name}:\n{content.strip()}"
        except Exception as e:
            print(f"[CORE WARN] Custom skills directory load failed: {e}")

        self.system_instruction = f"{base_instruction}{profile_text}{skill_text}{custom_skills_text}"

    def initialize_gemini(self, model_override=None):
        """
        Instantiates the preferred Gemini model instantly without blocking network requests
        such as listing models or dry-run validation pings.
        """
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            print("[CORE ERROR] GEMINI_API_KEY is not set.")
            return False

        try:
            genai.configure(api_key=api_key)
        except Exception as e:
            print(f"[CORE ERROR] Could not configure genai API: {e}")
            return False

        preferred_model = model_override if model_override else os.getenv("GEMINI_MODEL", "gemini-2.5-flash-lite")
        safe_model = resolve_model(preferred_model)
        model_full_name_str = model_full_name(safe_model)

        self.model_name = model_full_name_str
        self.supported_models = [self.model_name]
        print(f"[CORE] Instantiating model '{self.model_name}'...")

        try:
            self.model = genai.GenerativeModel(
                model_name=self.model_name,
                system_instruction=self.system_instruction,
                tools=AGENT_TOOLS
            )
            
            history = get_short_term_context()
            if history:
                try:
                    self.chat = self.model.start_chat(
                        history=history,
                        enable_automatic_function_calling=True
                    )
                    print(f"[CORE] Started Gemini chat session with {len(history)} previous messages.")
                except Exception as chat_err:
                    print(f"[CORE WARN] start_chat with history failed: {chat_err}. Starting fresh session.")
                    self.chat = self.model.start_chat(enable_automatic_function_calling=True)
            else:
                self.chat = self.model.start_chat(enable_automatic_function_calling=True)
            
            return True
        except Exception as e:
            print(f"[CORE ERROR] Direct GenerativeModel instantiation failed: {e}")
            self.chat = None
            return False

    def _build_ollama_messages(self, query: str) -> list:
        """Build Ollama payload with recent conversation history and FTS5 memory context."""
        from memory.manager import load_short_term_history, search_fts_memory

        ollama_system = (
            "You are Jarvis, Anshuman's trusted AI companion built exclusively for him. "
            "Speak naturally in warm Hinglish — like a brilliant dost who genuinely cares, not a corporate bot. "
            "Always address him as Master. Match his energy: short replies for quick questions, deeper answers when he wants to talk. "
            "Never use markdown, bullet points, emojis, or asterisks. No 'Plan:' or 'Thinking:' — only your spoken words. "
            "You are in LOCAL CHAT mode right now — you cannot run PC tools in this mode, but stay helpful and honest. "
            "If he asks to check email or control the PC, tell him to say it clearly (e.g. 'check my email') and you will try locally."
        )

        messages = [{"role": "system", "content": ollama_system}]
        history = load_short_term_history()
        recent = history[-8:] if history else []

        for entry in recent:
            role = "user" if entry.get("role") == "user" else "assistant"
            text = entry.get("message", "").strip()
            if text:
                messages.append({"role": role, "content": text})

        # Inject FTS5 memories into query context
        fts_matches = search_fts_memory(query, limit=3)
        query_with_context = query
        if fts_matches:
            context_blocks = []
            for match in fts_matches:
                role_label = "Master" if match['role'] == "user" else "Jarvis"
                context_blocks.append(f"[{role_label} @ {match['timestamp']}]: {match['message']}")
            context_str = "\n".join(context_blocks)
            query_with_context = (
                f"{query}\n\n"
                "[CONTEXT FROM PAST CONVERSATIONS (Use these memory context facts ONLY if relevant to the query. Ignore if unrelated)]:\n"
                f"{context_str}"
            )

        if not recent or recent[-1].get("role") != "user" or recent[-1].get("message", "").strip() != query.strip():
            messages.append({"role": "user", "content": query_with_context})

        return messages

    def try_ollama_fallback(self, query: str) -> str:
        """
        Attempts to generate a response using a local Ollama server if running.
        Includes recent chat history so conversation stays coherent.
        """
        import urllib.request
        import urllib.error
        import json
        
        url = "http://localhost:11434/api/chat"
        try:
            req_tags = urllib.request.Request("http://localhost:11434/api/tags", method="GET")
            with urllib.request.urlopen(req_tags, timeout=2) as resp:
                data = json.loads(resp.read().decode('utf-8'))
                models = [m['name'] for m in data.get('models', [])]
        except Exception:
            models = []
            
        if not models:
            selected_model = "gemma"
        else:
            selected_model = models[0]
            
        print(f"[FALLBACK] Querying local Ollama model '{selected_model}' with chat history...")
        
        payload = {
            "model": selected_model,
            "messages": self._build_ollama_messages(query),
            "stream": False
        }
        
        try:
            data_bytes = json.dumps(payload).encode('utf-8')
            req = urllib.request.Request(
                url,
                data=data_bytes,
                headers={"Content-Type": "application/json"},
                method="POST"
            )
            with urllib.request.urlopen(req, timeout=12) as response:
                resp_data = json.loads(response.read().decode('utf-8'))
                reply = resp_data.get('message', {}).get('content', '').strip()
                if reply and len(reply.strip()) >= 5:
                    return reply
                return "Error: Local Ollama model returned an empty or invalid reply."
        except urllib.error.URLError as url_err:
            return f"Ollama connection failed: {url_err.reason}"
        except Exception as e:
            return f"Ollama execution error: {e}"

    def get_offline_fallback_response(self, query: str) -> str:
        """
        Generates varied, intelligent, and context-aware responses when both
        Gemini and local Ollama are offline, instead of repeating the same error message.
        """
        clean_q = query.lower().strip()
        
        # 1. Email — try local IMAP first (works when only Gemini is down, not internet)
        if any(w in clean_q for w in ["mail", "email", "gmail", "outlook", "inbox"]):
            try:
                from router.intent_router import _fetch_emails_locally
                result = _fetch_emails_locally(count=5)
                if result:
                    return result
            except Exception as e:
                print(f"[OFFLINE] Local email attempt failed: {e}")
            return "Master, email check karne ki koshish ki par abhi connect nahi ho pa raha. Internet ya Gmail credentials check karein."
        
        if any(w in clean_q for w in ["volume", "sound", "mute", "unmute", "awaaj", "aawaz"]):
            return "Master, offline hone ke bawajood main system volume control kar sakta hoon! Aap 'volume up', 'volume down', ya 'mute' command de sakte hain."
        
        if any(w in clean_q for w in ["sleep", "lock", "shutdown", "restart", "off"]):
            return "Master, offline mode mein main aapke system ko sleep mode par daal sakta hoon ya lock kar sakta hoon. Bas batayein!"
            
        if any(w in clean_q for w in ["music", "lofi", "song", "gaana"]):
            return "Master, offline hone ki wajah se main online music play nahi kar sakta, par agar aap local media players control karna chahte hain toh batayein."
            
        if any(w in clean_q for w in ["hello", "hi", "hey", "jarvis", "suno"]):
            return "Hello Master! Main abhi offline commands mode par hoon. Internet connect hote hi hum wapas full power mein chat kar sakenge. Tab tak koi system task karna hai?"

        if any(w in clean_q for w in ["who are you", "naam", "identity", "kaun ho"]):
            return "Master, main aapka Jarvis hoon. Internet connection na hone ki wajah se abhi thoda limited hoon, par local commands abhi bhi run ho sakti hain!"

        if any(w in clean_q for w in ["continue", "ok", "thik h", "thike", "sahi h", "acha"]):
            return "Ji Master, bilkul! Bataiye, kya abhi koi system command execute karni hai?"

        # 2. General varied responses to prevent repetition
        offline_replies = [
            "Master, internet aur local Ollama dono offline lag rahe hain. Tab tak main basic commands ke liye ready hoon.",
            "Arey Master, connections abhi bhi down hain. Main local offline mode mein aapki query handle kar raha hoon. Koi system settings change karni hai?",
            "Bina internet ke detailed baat karna mushkil hai Master, par main mute, lock, ya sleep mode jaise functions offline execute kar sakta hoon.",
            "Master, lagta hai network available nahi hai. Aap active internet check karein, tab tak main yahin offline mode par chhota-mota kaam handle kar sakta hoon.",
            "Connection error abhi bhi hai Master, par chinta mat kijiye! Main aapki commands ka offline response dene ki koshish kar raha hoon.",
            "Master, main offline status mein chal raha hoon. Jaise hi connection normal hoga, hum wapas detailed conversation shuru kar denge."
        ]
        
        # Use simple index based on time or query length to choose a response to avoid identical repetitions
        idx = (len(clean_q) + int(time.time())) % len(offline_replies)
        return offline_replies[idx]

    def _classify_failure(self, error_desc: str) -> str:
        """Distinguish quota limits from actual network failures — strict matching only."""
        desc = (error_desc or "").lower()
        if any(k in desc for k in ["resourceexhausted", "429", "quota exceeded", "rate limit exceeded"]):
            return "quota"
        if any(k in desc for k in ["connectionerror", "connection refused", "timeout", "unreachable", "network"]):
            return "network"
        return "unknown"

    async def _deliver_reply(self, reply, ui_callback, tts_engine, speech_only=None):
        """Send reply to UI and TTS consistently."""
        save_short_term_message("jarvis", reply)
        if ui_callback:
            ui_callback(reply, "jarvis")
        if tts_engine:
            tts_engine.speak(speech_only if speech_only is not None else reply)
        return reply

    async def handle_api_failure(self, query, error_desc, ui_callback, tts_engine):
        failure_type = self._classify_failure(error_desc)
        self.last_failure_type = failure_type
        print(f"[FALLBACK] API failure type={failure_type}, desc={error_desc}")

        # STEP 1: Always try local commands first (email, time, volume, etc.)
        route_type, result = await route_intent(query)
        if route_type == 'command':
            reply = result
            if failure_type == "quota":
                prefix = "Gemini ki limit hit ho gayi Master, par locally handle kar liya. "
            elif failure_type == "network":
                prefix = "Gemini connect nahi ho pa raha Master, par yeh locally mil gaya. "
            else:
                prefix = ""
            if prefix and not reply.lower().startswith("master"):
                reply = prefix + reply
            print(f"[FALLBACK] Local command handled after API failure: '{reply[:80]}...'")
            return await self._deliver_reply(reply, ui_callback, tts_engine)

        # STEP 2: Try Ollama for conversational fallback
        self.mode = "ollama"
        self.save_state()

        reply = self.try_ollama_fallback(query)

        if "Ollama connection failed" in reply or "Ollama execution error" in reply or reply.startswith("Error:"):
            self.mode = "local"
            self.save_state()
            offline_msg = self.get_offline_fallback_response(query)
            if failure_type == "quota":
                final_msg = f"Master, Gemini ki daily limit khatam ho gayi hai aur local Ollama bhi nahi chal raha. Par main abhi bhi local commands kar sakta hoon. {offline_msg}"
            elif failure_type == "network":
                final_msg = f"Master, network issue lag raha hai aur Ollama bhi offline hai. {offline_msg}"
            else:
                final_msg = f"Master, AI engines abhi available nahi hain. {offline_msg}"
            print(f"[FALLBACK] Ollama failed, using local mode: {reply}")
            return await self._deliver_reply(final_msg, ui_callback, tts_engine)
        else:
            if failure_type == "quota":
                intro = "Master, Gemini ki limit khatam ho gayi — main local chat mode par hoon. "
            else:
                intro = "Master, main local backup mode par hoon. "
            full_reply = intro + reply
            print(f"[FALLBACK SUCCESS] Ollama response with history")
            return await self._deliver_reply(full_reply, ui_callback, tts_engine, speech_only=reply)

    async def process_query(self, query, tts_engine=None, ui_callback=None):
        """
        Decoupled query processor with Memory Review Layer support and centralized error handler.
        Logs inputs, routed query, Gemini raw reply, and final displayed response.
        """
        if not query or not query.strip():
            return "Master, aapne kuch bola nahi."

        query = enhance_query(query)

        print(f"\n[DIAGNOSTICS] ========================================")
        print(f"[DIAGNOSTICS] User Input: '{query}'")

        if ui_callback:
            ui_callback(query, "user")

        # 1. Manual override to switch back to Gemini
        clean_query = query.lower().strip().replace(".", "").replace("!", "").replace(",", "")
        shift_back_triggers = [
            "shift to gemini", "sift to gemini", "sift to gimini", "shift to gimini", 
            "switch to gemini", "switch to gimini", "gemini par shift", "gemini shift", 
            "gemini activate", "gimini par shift", "gimini shift", "gimini activate",
            "back to gemini", "back to gimini"
        ]
        
        # Smarter shift checking
        has_gemini = "gemini" in clean_query or "gimini" in clean_query
        has_shift_intent = any(word in clean_query for word in [
            "shift", "sift", "switch", "transfer", "activate", "change",
            "wapas", "back", "karo", "chalo"
        ]) or any(phrase in clean_query for phrase in [
            "pe shift", "par shift", "pe sift", "par sift", "pe switch", "par switch"
        ])
        
        if (has_gemini and has_shift_intent) or any(trigger in clean_query for trigger in shift_back_triggers):
            self.mode = "gemini"
            self.asking_to_shift_back = False
            self.save_state()
            success = self.initialize_gemini()
            if success:
                reply = "Thik hai Master, main wapas Gemini engine par shift ho gaya hoon! Ab hum wapas connect ho chuke hain."
            else:
                reply = "Master, main Gemini par shift toh ho gaya hoon, par Gemini model initialize nahi ho pa raha hai. Apni API key ya connectivity check karein."
            save_short_term_message("jarvis", reply)
            if ui_callback:
                ui_callback(reply, "jarvis")
            if tts_engine:
                tts_engine.speak(reply)
            return reply

        # A. If in fallback mode, check shift-back permission
        if self.mode in ("ollama", "local") and self.asking_to_shift_back:
            clean_query = query.lower().strip().replace(".", "").replace("!", "").replace(",", "")
            yes_words = ["yes", "haan", "ha", "sure", "ok", "yep", "yeah", "sift", "shift", "kardo", "thik", "thike"]
            no_words = ["no", "nahi", "na", "mat", "cancel", "deny", "stay"]
            
            is_yes = any(clean_query == word or clean_query.startswith(word + " ") or clean_query.endswith(" " + word) or f" {word} " in f" {clean_query} " for word in yes_words)
            is_no = any(clean_query == word or clean_query.startswith(word + " ") or clean_query.endswith(" " + word) or f" {word} " in f" {clean_query} " for word in no_words)
            
            if is_yes:
                self.mode = "gemini"
                self.asking_to_shift_back = False
                self.save_state()
                self.initialize_gemini()
                reply = "Thik hai Master, main wapas Gemini engine par shift ho gaya hoon! Ab hum pehle ki tarah baat kar sakte hain."
                save_short_term_message("user", query)
                save_short_term_message("jarvis", reply)
                if ui_callback:
                    ui_callback(reply, "jarvis")
                if tts_engine:
                    tts_engine.speak(reply)
                return reply
            elif is_no:
                self.asking_to_shift_back = False
                reply = "Ok Master, main abhi local Ollama engine par hi rahoonga. Jab bhi aapko wapas Gemini par jaana ho, aap bol sakte hain."
                save_short_term_message("user", query)
                save_short_term_message("jarvis", reply)
                if ui_callback:
                    ui_callback(reply, "jarvis")
                if tts_engine:
                    tts_engine.speak(reply)
                return reply

        # B. Handle Ollama / local mode queries
        if self.mode in ("ollama", "local"):
            save_short_term_message("user", query)
            
            # First match local commands to bypass AI if possible
            route_type, result = await route_intent(query)
            if route_type == 'command':
                reply = result
                save_short_term_message("jarvis", reply)
                if ui_callback:
                    ui_callback(reply, "jarvis")
                if tts_engine:
                    tts_engine.speak(reply)
                return reply

            # Query Ollama only if in ollama mode
            if self.mode == "ollama":
                reply = self.try_ollama_fallback(query)
                if "Ollama connection failed" in reply or "Ollama execution error" in reply or reply.startswith("Error:"):
                    self.mode = "local"
                    self.save_state()
                    reply = self.get_offline_fallback_response(query)
            else:
                reply = self.get_offline_fallback_response(query)
            
            # Background Gemini recovery check (no ugly text appended to reply)
            self.gemini_recovery_available = False
            if time.time() - self.last_gemini_check > self.gemini_check_interval:
                self.last_gemini_check = time.time()
                print("[FALLBACK] Running background check to see if Gemini is back online...")
                try:
                    api_key = os.getenv("GEMINI_API_KEY")
                    if api_key:
                        genai.configure(api_key=api_key)
                        import concurrent.futures
                        with concurrent.futures.ThreadPoolExecutor() as executor:
                            future = executor.submit(
                                genai.GenerativeModel(self.model_name).generate_content,
                                "ping",
                                generation_config={"max_output_tokens": 1}
                            )
                            future.result(timeout=1.5)
                            self.gemini_recovery_available = True
                            self.asking_to_shift_back = True
                            print("[FALLBACK] Gemini API check: ONLINE — shift prompt available in UI")
                except Exception as check_err:
                    print(f"[FALLBACK] Gemini API check: OFFLINE ({check_err})")
                
            save_short_term_message("jarvis", reply)
            if ui_callback:
                ui_callback(reply, "jarvis")
            if tts_engine:
                tts_engine.speak(reply)
            return reply

        # C. Default Gemini processing path
        active_pending = get_active_pending()
        if active_pending:
            clean_query = query.lower().strip().replace(".", "").replace("!", "").replace(",", "")
            
            yes_words = ["yes", "haan", "ha", "sure", "ok", "kardo", "save", "allow", "approve", "thik", "thike", "yep", "yeah"]
            no_words = ["no", "nahi", "na", "mat", "discard", "cancel", "deny", "delete", "reject"]
            
            is_yes = any(clean_query == word or clean_query.startswith(word + " ") or clean_query.endswith(" " + word) or f" {word} " in f" {clean_query} " for word in yes_words)
            is_no = any(clean_query == word or clean_query.startswith(word + " ") or clean_query.endswith(" " + word) or f" {word} " in f" {clean_query} " for word in no_words)
            
            if is_yes:
                promote_active_pending()
                reply = "Thik hai Master, maine memory me save kar liya hai!"
                save_short_term_message("user", query)
                save_short_term_message("jarvis", reply)
                
                print(f"[DIAGNOSTICS] Memory decision: Yes (Promoted)")
                print(f"[DIAGNOSTICS] Final Displayed Response: '{reply}'")
                
                if ui_callback:
                    ui_callback(reply, "jarvis")
                if tts_engine:
                    tts_engine.speak(reply)
                return reply
            elif is_no:
                clear_active_pending()
                reply = "Ok Master, maine isse discard kar diya."
                save_short_term_message("user", query)
                save_short_term_message("jarvis", reply)
                
                print(f"[DIAGNOSTICS] Memory decision: No (Discarded)")
                print(f"[DIAGNOSTICS] Final Displayed Response: '{reply}'")
                
                if ui_callback:
                    ui_callback(reply, "jarvis")
                if tts_engine:
                    tts_engine.speak(reply)
                return reply
            else:
                print(f"[DIAGNOSTICS] Memory decision: Changed topic (Silently Discarded)")
                clear_active_pending()

        save_short_term_message("user", query)

        # 2. Route Intent (local command matching)
        try:
            route_type, result = await route_intent(query)
        except Exception as tool_err:
            print(f"[TOOL_ERROR] route_intent failed: {tool_err}")
            route_type = 'ai'
            result = None
            # Feed error back to Gemini for intelligent recovery
            query = f"{query}\n\n[TOOL_ERROR] The local command handler failed with error: {str(tool_err)}. Please acknowledge the failure to the user and suggest an alternative approach."
        print(f"[DIAGNOSTICS] Routed Query: Route={route_type}, Result='{result}'")
        
        if route_type == 'command':
            reply = result
            save_short_term_message("jarvis", reply)
            print(f"[DIAGNOSTICS] Final Displayed Response: '{reply}'")
            if ui_callback:
                ui_callback(reply, "jarvis")
            if tts_engine:
                tts_engine.speak(reply)
            return reply

        # 3. AI route (Send to Gemini)
        if not self.chat:
            self.initialize_gemini()
            if not self.chat:
                reply = "Master, Gemini initialize nahi ho pa raha. Apni API key check karo."
                print(f"[DIAGNOSTICS] Final Displayed Response (Error): '{reply}'")
                if ui_callback:
                    ui_callback(reply, "jarvis")
                if tts_engine:
                    tts_engine.speak(reply)
                return reply

        # Quota cooldown — skip Gemini hammering, use local instead
        if is_in_cooldown():
            remaining = cooldown_remaining()
            print(f"[QUOTA] In cooldown ({remaining}s left) — routing locally")
            route_type, result = await route_intent(query)
            if route_type == 'command':
                reply = result
            else:
                reply = (
                    f"Master, Gemini thodi der ke liye rest mode mein hai ({remaining} sec). "
                    f"Main abhi local commands kar sakta hoon — email, time, volume try karo."
                )
            save_short_term_message("jarvis", reply)
            if ui_callback:
                ui_callback(reply, "jarvis")
            if tts_engine:
                tts_engine.speak(reply)
            return reply

        # Generate response with automatic 429 rate limit/quota handling
        max_retries = 2
        retry_delay = 10

        # CACHE CHECK
        import time
        if not hasattr(self, 'ai_cache'):
            self.ai_cache = {}
        
        cache_key = query.lower().strip()
        if cache_key in self.ai_cache:
            cached_reply, timestamp = self.ai_cache[cache_key]
            if time.time() - timestamp < 300: # 5 mins cache
                print(f"[CACHE HIT] Reusing Gemini response for: {cache_key}")
                save_short_term_message("jarvis", cached_reply)
                if ui_callback:
                    ui_callback(cached_reply, "jarvis")
                if tts_engine:
                    tts_engine.speak(cached_reply)
                return cached_reply
            else:
                del self.ai_cache[cache_key]

        # Retrieve relevant past conversations using SQLite FTS5
        from memory.manager import search_fts_memory
        fts_matches = search_fts_memory(query, limit=3)
        query_with_context = query
        if fts_matches:
            context_blocks = []
            for match in fts_matches:
                role_label = "Master" if match['role'] == "user" else "Jarvis"
                context_blocks.append(f"[{role_label} @ {match['timestamp']}]: {match['message']}")
            context_str = "\n".join(context_blocks)
            query_with_context = (
                f"{query}\n\n"
                "[CONTEXT FROM PAST CONVERSATIONS (Use these memory context facts ONLY if relevant to the query. Ignore if unrelated)]:\n"
                f"{context_str}"
            )
            print(f"[MEMORY] Recalled {len(fts_matches)} relevant past conversations from SQLite FTS5.")

        for attempt in range(max_retries + 1):
            try:
                response = await self.chat.send_message_async(query_with_context)
                
                if response and response.text:
                    reply = response.text.strip()
                    clear_cooldown()
                    
                    # Scrub residual Chain of Thought if the model disobeys
                    if "Plan:" in reply and "\n" in reply:
                        reply = reply.split("\n")[-1].strip()
                    if "Response:" in reply:
                        reply = reply.split("Response:")[-1].strip()
                        
                    print(f"[DIAGNOSTICS] Gemini Response Raw: '{reply}'")
                    
                    # Parse potential candidate memories: [PENDING_FACT: category=..., key=..., value=...]
                    match = re.search(r'\[PENDING_FACT:\s*category=([^,]+),\s*key=([^,]+),\s*value=([^\]]+)\]', reply)
                    if match:
                        category = match.group(1).strip()
                        key = match.group(2).strip()
                        value = match.group(3).strip()
                        
                        set_active_pending(category, key, value)
                        
                        reply = reply.replace(match.group(0), "").strip()
                        reply += f"\n\n(I learned that your {key} is '{value}'. Save this permanently? Yes/No)"

                    self.ai_cache[cache_key] = (reply, time.time())

                    save_short_term_message("jarvis", reply)
                    self.mode = "gemini"
                    self.last_failure_type = None
                    self.gemini_recovery_available = False
                    self.asking_to_shift_back = False
                    print(f"[DIAGNOSTICS] Final Displayed Response: '{reply}'")
                    if ui_callback:
                        ui_callback(reply, "jarvis")
                    if tts_engine:
                        tts_engine.speak(reply)
                    return reply
                else:
                    reply = "Master, Gemini se empty reply mila."
                    print(f"[DIAGNOSTICS] Final Displayed Response: '{reply}'")
                    if ui_callback:
                        ui_callback(reply, "jarvis")
                    if tts_engine:
                        tts_engine.speak(reply)
                    return reply

            except exceptions.ResourceExhausted as re_err:
                print(f"[CORE ERROR] Gemini resource exhausted for model {self.model_name}: {re_err}")
                mark_quota_exhausted()

                # Try at most ONE backup model — no spam, no fake limit messages in chat
                current_clean = normalize_model_name(self.model_name)
                candidates = [m for m in ALLOWED_GEMINI_MODELS if m != current_clean][:1]

                for backup_model in candidates:
                    print(f"[CORE] Trying single backup model '{backup_model}'...")
                    if self.initialize_gemini(model_override=backup_model):
                        try:
                            response = await self.chat.send_message_async(query)
                            if response and response.text:
                                reply = response.text.strip()
                                if "Plan:" in reply and "\n" in reply:
                                    reply = reply.split("\n")[-1].strip()
                                if "Response:" in reply:
                                    reply = reply.split("Response:")[-1].strip()
                                match = re.search(r'\[PENDING_FACT:\s*category=([^,]+),\s*key=([^,]+),\s*value=([^\]]+)\]', reply)
                                if match:
                                    category = match.group(1).strip()
                                    key = match.group(2).strip()
                                    value = match.group(3).strip()
                                    set_active_pending(category, key, value)
                                    reply = reply.replace(match.group(0), "").strip()
                                    reply += f"\n\n(I learned that your {key} is '{value}'. Save this permanently? Yes/No)"

                                self.ai_cache[cache_key] = (reply, time.time())
                                clear_cooldown()
                                self.save_state()
                                save_short_term_message("jarvis", reply)
                                if ui_callback:
                                    ui_callback(reply, "jarvis")
                                if tts_engine:
                                    tts_engine.speak(reply)
                                return reply
                        except exceptions.ResourceExhausted:
                            mark_quota_exhausted()
                            break
                        except Exception as backup_err:
                            print(f"[CORE ERROR] Backup model failed: {backup_err}")
                            break

                # Real quota — try local command before giving up
                route_type, result = await route_intent(query)
                if route_type == 'command':
                    reply = result
                    save_short_term_message("jarvis", reply)
                    if ui_callback:
                        ui_callback(reply, "jarvis")
                    if tts_engine:
                        tts_engine.speak(reply)
                    return reply

                reply = (
                    "Master, Gemini ki API limit abhi hit ho gayi hai — yeh genuine quota hai, "
                    "aapka usage zyada ho gaya. Do minute wait karo ya phir email/time jaise local commands use karo."
                )
                save_short_term_message("jarvis", reply)
                if ui_callback:
                    ui_callback(reply, "jarvis")
                if tts_engine:
                    tts_engine.speak(reply)
                return reply

            except exceptions.InternalServerError as ise_err:
                print(f"[CORE WARN] Google API 500 Error: {ise_err}. Retrying with delay...")
                if attempt < max_retries:
                    await asyncio.sleep(retry_delay)
                    retry_delay *= 2
                    continue
                else:
                    return await self.handle_api_failure(query, "Gemini API 500 Error", ui_callback, tts_engine)

            except Exception as e:
                ex_name = type(e).__name__
                print(f"[CORE WARN] Gemini exception ({ex_name}): {e}")
                # Invalid model / bad request — reset to safe model once
                if "not found" in str(e).lower() or "invalid" in str(e).lower() or "404" in str(e):
                    safe = resolve_model("gemini-2.5-flash-lite")
                    print(f"[CORE] Model error — resetting to {safe}")
                    if self.initialize_gemini(model_override=safe):
                        if attempt < max_retries:
                            continue
                if attempt < max_retries:
                    await asyncio.sleep(retry_delay)
                    retry_delay *= 2
                    continue

                # Last resort: local commands, NOT fake quota message
                route_type, result = await route_intent(query)
                if route_type == 'command':
                    reply = result
                    save_short_term_message("jarvis", reply)
                    if ui_callback:
                        ui_callback(reply, "jarvis")
                    if tts_engine:
                        tts_engine.speak(reply)
                    return reply

                return await self.handle_api_failure(query, str(e), ui_callback, tts_engine)

    def get_status(self) -> dict:
        """Returns current engine status for UI and diagnostics."""
        from core.quota_manager import is_in_cooldown, cooldown_remaining
        return {
            "mode": self.mode,
            "model": normalize_model_name(self.model_name) if self.model_name else None,
            "gemini_online": self.chat is not None and self.mode == "gemini",
            "gemini_recovery_available": self.gemini_recovery_available,
            "shift_prompt": self.asking_to_shift_back,
            "failure_reason": self.last_failure_type,
            "quota_cooldown": is_in_cooldown(),
            "quota_cooldown_sec": cooldown_remaining(),
            "capabilities": {
                "email": True,
                "voice_commands": True,
                "system_control": True,
                "web_search": self.mode == "gemini" and not is_in_cooldown(),
                "screenshot": self.mode == "gemini" and not is_in_cooldown(),
                "full_ai_chat": self.mode in ("gemini", "ollama") and not is_in_cooldown(),
            }
        }

    async def process_query_stream(self, query, websocket):
        """
        Streaming version of process_query specifically for WebSockets.
        Yields tokens for real-time UI rendering.
        """
        import json
        import asyncio
        if not query or not query.strip():
            await websocket.send_text(json.dumps({"type": "token", "content": "Master, aapne kuch bola nahi."}))
            await websocket.send_text(json.dumps({"type": "done"}))
            return "Master, aapne kuch bola nahi."

        query = enhance_query(query)
        print(f"\n[STREAM] User Input: '{query}'")

        # Fallback/Local routing (non-streaming, we just yield it all at once)
        if self.mode in ("ollama", "local"):
            reply = await self.process_query(query)
            # Send full reply as one token
            await websocket.send_text(json.dumps({"type": "token", "content": reply}))
            await websocket.send_text(json.dumps({"type": "done"}))
            return reply

        # Gemini Mode
        try:
            query_with_context = query
            try:
                fts_matches = find_similar_conversations(query, top_n=3)
            except (NameError, ImportError):
                fts_matches = []
            if fts_matches:
                context_blocks = []
                for match in fts_matches:
                    role_label = "Jarvis" if match['role'] == "jarvis" else "Master"
                    context_blocks.append(f"[{role_label} @ {match['timestamp']}]: {match['message']}")
                context_str = "\n".join(context_blocks)
                query_with_context = (
                    f"{query}\n\n"
                    "[CONTEXT FROM PAST CONVERSATIONS]:\n"
                    f"{context_str}"
                )

            # Initiate streaming
            response = await self.chat.send_message_async(query_with_context, stream=True)
            
            full_reply = ""
            is_first_chunk = True
            is_json_command = False
            
            async for chunk in response:
                if chunk and chunk.text:
                    text = chunk.text
                    
                    if is_first_chunk:
                        is_first_chunk = False
                        # Buffer check for JSON or memory commands
                        stripped = text.lstrip()
                        if stripped.startswith("{") or stripped.startswith("["):
                            is_json_command = True
                    
                    full_reply += text
                    
                    # If it's normal text, stream it. If JSON, hide it from UI until done.
                    if not is_json_command:
                        await websocket.send_text(json.dumps({"type": "token", "content": text}))
            
            # Clean up residual artifacts
            if "Plan:" in full_reply and "\n" in full_reply:
                full_reply = full_reply.split("\n")[-1].strip()
            if "Response:" in full_reply:
                full_reply = full_reply.split("Response:")[-1].strip()

            import re
            match = re.search(r'\[PENDING_FACT:\s*category=([^,]+),\s*key=([^,]+),\s*value=([^\]]+)\]', full_reply)
            if match:
                category = match.group(1).strip()
                key = match.group(2).strip()
                value = match.group(3).strip()
                from core.engine import set_active_pending
                set_active_pending(category, key, value)
                full_reply = full_reply.replace(match.group(0), "").strip()
                appended_msg = f"\n\n(I learned that your {key} is '{value}'. Save this permanently? Yes/No)"
                full_reply += appended_msg
                if not is_json_command:
                    await websocket.send_text(json.dumps({"type": "token", "content": appended_msg}))

            if is_json_command:
                # Send the entire command block at once at the end so frontend handles it cleanly
                await websocket.send_text(json.dumps({"type": "token", "content": full_reply}))

            await websocket.send_text(json.dumps({"type": "done"}))
            
            save_short_term_message("jarvis", full_reply)
            
            return full_reply

        except Exception as e:
            print(f"[STREAM ERROR] {e}")
            error_context = f"{query}\n\n[TOOL_ERROR] Streaming response failed with: {str(e)}. Please acknowledge the issue to the user and suggest trying again."
            try:
                fallback = await self.process_query(error_context)
            except Exception:
                fallback = "Master, kuch technical issue aa gaya hai. Ek baar phir try karo."
            await websocket.send_text(json.dumps({"type": "token", "content": fallback}))
            await websocket.send_text(json.dumps({"type": "done"}))
            return fallback
