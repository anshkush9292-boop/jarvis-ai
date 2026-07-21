Jarvis Enhancement Master Plan 2026

Puri duniya ka research karke yeh report banayi hai. Teri current Jarvis setup solid hai — FastAPI backend, Gemini + Ollama dual brain, 17 agent tools, Edge TTS, Google STT, aur ek slick UI. Lekin jo "kuch missing" feel hota hai, uska main reason hai: **Jarvis abhi bhi primarily reactive hai** — tu bolega, woh karega. Iron Man ka Jarvis proactive tha, apne aap sochta tha, nudges deta tha, aur surroundings ko samajhta tha. Yeh report exactly uss gap ko bridge karegi. Tere **8GB RAM + Intel HD Graphics 3000** ke constraints ko mind mein rakhte hue, sirf wohi technologies recommend ki hain jo actually chalengi teri machine pe bina lagaye.

Main pain points jinhe yeh report solve karega: **quota cooldown loop** (sabse annoying), **shallow web search** (DDG scraping fragile hai), **no proactive behavior** (sirf command-driven), **flat JSON memory** (no semantic recall), aur **limited remote access** (sirf local WiFi). Har recommendation ke saath exact implementation steps, code snippets, aur resource estimates hain.

Priority pehle do categories ko di gayi hai: **Critical Fixes** (Week 1-2) jo immediate relief denge, aur **High-Impact Enhancements** (Week 3-8) jo Jarvis ko truly next-level banayenge. Advanced features (Month 2+) ko tab suggest kiya gaya hai jab foundation solid ho.

Critical Fixes — Immediate Relief (Week 1-2)

Smart Quota Fallback — Cooldown Loop Kill

Problem: **429 rate-limit hit hone pe Jarvis baar-baar "rest mode" message repeat karta hai**, jo ekdum irritating hai. 90-second cooldown ke beech mein agar user kuch bole, toh wohi message wapas — ek infinite loop jaisa feel hota hai. [^26^] Research se pata chala hai ki production AI agents mein yeh sabse common UX failure hai. User ko lagna chahiye ki Jarvis hamesha "on" hai, chahe API quota khatam ho.

Solution: **Three-layer silent fallback system** implement karo. Layer 1: Gemini quota hit hone pe **turant Ollama small model mein switch** — phi3:mini (2.3GB) ya tinyllama (0.7GB) dono 8GB RAM mein comfortably chalte hain. [^37^] Ollama pehle se installed hai, toh bas engine.py mein exception handler update karna hai. Layer 2: Agar Ollama bhi fail ya user ne offline mode prefer kiya, toh **rule-based local replies** — intent_router.py jaisa hi simple regex system jo time, date, weather, volume, media commands handle kar sake bina kisi AI ke. Layer 3: **Smart retry logic** jo actual Retry-After header padhe aur exact time tak background mein wait kare, beech mein user ko pareshan na kare.

Implementation mein engine.py ke Gemini call block mein try-except wrap karo. 429 exception catch hone pe: (1) UI ko silent "Switching to offline mode" badge bhejo, (2) Ollama ko stream kar do, (3) Background thread mein quota reset check karo. Agar within 10 sec new message aaye toh offline reply do, phir quota restore hone par auto-resume. [^26^] LangGraph ke checkpointer pattern se inspired — state persist karo, loop mat banao. Iska effect yeh hoga ki **user kabhi bhi irritating loop nahi sunega** — Jarvis chupchaap kaam karta rahega, mode badge bas color change hoga (blue → orange → gray).

| Layer | Trigger | Response | User Experience |
|-------|---------|----------|-----------------|
| Gemini Active | Normal operation | Full tools + smart replies | Blue badge, all features |
| Ollama Fallback | 429 / quota hit | Local LLM, limited tools | Orange badge, basic chat |
| Offline Mode | No internet / user pref | Rule-based only | Gray badge, commands only |
| Smart Retry | Background recovery | Auto-resume when quota back | Silent, no interruption |

Deep Web Search — DDG Scraping Hatao

Problem: Current setup mein **urllib + regex se DuckDuckGo HTML parse karna extremely fragile hai**. [^7^] DDG kabhi bhi HTML structure change kar sakta hai, rate-limit laga sakta hai, ya JavaScript-rendered content ko block kar sakta hai. Result: superficial answers, broken search, aur "web search failed" errors. Real-world AI assistants mein web search sabse important tool hai — agar yeh reliable nahi, toh Jarvis ka IQ 50% drop ho jata hai.

Solution: **Brave Search API ya Tavily API integrate karo** — dono hi free tier mein **1,000 queries/month** dete hain, AI-optimized output return karte hain. [^14^] Brave Search ka Agent Score **14.89/15** hai benchmark mein (highest), aur latency sirf **669ms** hai. [^15^] Tavily thoda slow hai (~998ms) lekin LangChain ke saath native integration hai. [^22^] Dono mein se koi bhi le lo — implementation sirf 10 lines ka hai.

Search depth ke liye: Top 3 results ka full content **Jina Reader API** (free, no API key) ya **r.jina.ai** endpoint se extract karo — bas URL ke aage `r.jina.ai/` lagao aur clean Markdown milega. [^6^] Phir woh content Gemini ko summary ke liye do — ab Jarvis ke paas "search result snippet" nahi, **poori article ka context** hoga. [^16^] Isse Jarvis research-oriented answers de paayega jaise: "SEO ke latest trends 2026 mein yeh hain... [Source: Moz Blog, Search Engine Journal]".

| API | Free Tier | Quality Score | Latency | Best For |
|-----|-----------|---------------|---------|----------|
| Brave Search | $5 credit (~1K queries) [^15^] | 14.89/15 (highest) | 669ms | Production, speed |
| Tavily | 1,000 credits/month [^14^] | 13.67/15 | 998ms | LangChain integration |
| Serper | 2,500 queries/month [^14^] | 13.5/15 | ~2s | Budget-conscious |
| Jina Reader | Unlimited (rate-limited) [^6^] | Content extraction | ~1s | Full page reading |

Code skeleton for Brave Search integration:

```python
import requests, os

def brave_search(query: str, num_results: int = 5) -> list:
    headers = {"Accept": "application/json", "X-Subscription-Token": os.getenv("BRAVE_API_KEY")}
    resp = requests.get("https://api.search.brave.com/res/v1/web/search", 
                        params={"q": query, "count": num_results}, headers=headers, timeout=10)
    results = resp.json().get("web", {}).get("results", [])
    return [{"title": r["title"], "url": r["url"], "snippet": r["description"]} for r in results]

def deep_search(query: str) -> str:
    results = brave_search(query, 3)
    full_texts = []
    for r in results:
        try:
            jina = requests.get(f"https://r.jina.ai/{r['url']}", timeout=15)
            full_texts.append(f"Source: {r['url']}\n{jina.text[:2000]}")
        except: 
            full_texts.append(f"Source: {r['url']}\n{r['snippet']}")
    return "\n\n---\n\n".join(full_texts)
```

High-Impact Enhancements (Week 3-8)

Vector Memory + Semantic Recall (ChromaDB + all-MiniLM)

Current Problem: **Long-term memory flat JSON mein hai** — sirf exact keyword match se recall hota hai. Agar tu bolega "Maine kal SEO ke baare mein kya kaha tha?", toh exact "SEO" word chahiye. Semantic search nahi hai — matlab "search engine optimization" bolo toh match nahi karega. [^34^] Real AI assistants ki memory vector embeddings pe based hoti hai jo meaning samajhte hain.

Solution: **ChromaDB + all-MiniLM-L6-v2** integrate karo. ChromaDB ek **lightweight vector database** hai jo laptop pe comfortably chalti hai — baseline memory sirf **~500MB** hai. [^8^] all-MiniLM-L6-v2 sirf **22MB** ka model hai jo CPU pe **14,200 sentences/minute** process karta hai, aur 384-dimensional embeddings generate karta hai. [^52^][^56^] Yeh combination teri 8GB machine pe easily chalega.

Implementation: Har conversation ko chunks mein tod ke embeddings generate karo, ChromaDB mein store karo. Jab user kuch puche, toh query ka embedding banao aur **cosine similarity** se top 5 relevant past conversations retrieve karo. [^62^] Phir woh context Gemini ke prompt mein inject karo — ab Jarvis "yaad" kar paayega ki tumne 3 din pehle kya discuss kiya tha, bina exact word match ke.

Document ingestion bhi add karo: PDF, DOCX, markdown files ko **unstructured** library se parse karo, chunks mein tod ke vector DB mein daal do. [^34^] Ab Jarvis teri study notes, marketing documents, ya project files ko bhi "yaad" rakh paayega. Memory manager ko extend karo — approved facts vector DB mein auto-store honge, aur pending facts ke liye approval flow same rahega.

| Component | Resource Usage | Setup Complexity | Benefit |
|-----------|---------------|------------------|---------|
| ChromaDB | ~500MB RAM [^8^] | `pip install chromadb` | Vector storage + search |
| all-MiniLM-L6-v2 | 22MB model, CPU-only [^52^] | `pip install sentence-transformers` | 14.2K sentences/min |
| Unstructured | ~200MB | `pip install unstructured` | PDF/DOCX parsing |
| Total overhead | ~800MB RAM | 3 pip installs | Semantic memory for Jarvis |

Proactive AI — Jab Jarvis Khud Pehle Bole

Current Problem: **Jarvis sirf command-driven hai** — tu bolega tabhi bolega. Real assistant proactive hota hai: "Ansh, 10 min mein meeting hai", "Tumne 3 din se reminder follow nahi kiya", "CPU load zyada hai, VS Code band karoon?". [^3^] Top-tier AI assistants (alfred_, Lindy) mein **autonomy score 5/5** hai — woh bina prompt ke kaam karte hain. [^2^]

Solution: **APScheduler se background event loop** chalao har 15-30 min mein. [^26^] Yeh lightweight scheduler hai jo separate thread mein chalta hai — CPU load negligible hai. Isme check karo: (1) Calendar meetings — agar upcoming meeting 10 min mein hai aur focus mode off hai, toh voice alert bhejo. (2) Reminders — due reminders ko speak kar do. (3) System health — CPU > 85% ya RAM > 90% ho toh warning. (4) News/internet watcher — specific keywords (competitor names, industry trends) pe alert. (5) Email digest — har 2 ghante mein important email summary.

APScheduler ka code skeleton:

```python
from apscheduler.schedulers.background import BackgroundScheduler
from datetime import datetime, timedelta

sched = BackgroundScheduler()

def proactive_checks():
    # Calendar check
    upcoming = get_calendar_events(minutes_ahead=15)
    for event in upcoming:
        if not is_focus_mode_on():
            speak(f"Ansh, '{event['title']}' 15 minute mein hai.")
    
    # Due reminders
    due = get_due_reminders()
    for r in due:
        speak(f"Reminder: {r['text']}")
    
    # System health
    cpu, ram = get_system_stats()
    if cpu > 85:
        speak(f"CPU load {cpu}% hai. Kuch apps band karoon?")

sched.add_job(proactive_checks, 'interval', minutes=15)
sched.start()
```

Personality adaptation bhi add karo: **TextBlob ya lightweight sentiment analysis** se user ka mood detect karo. [^26^] Agar text mein frustration signals hain (caps, repeated words, negative words), toh tone softer kar do. Agar "developer mode" ya technical terms zyada use ho rahe hain, toh concise technical replies do. Yeh adaption memory mein store ho — over time Jarvis Anshuman ki preferences seekh lega.

Screen OCR + Desktop Automation (MSS + Tesseract + PyAutoGUI)

Current Problem: Jarvis sirf apps open kar sakta hai — **andar kya ho raha hai, woh nahi dekh sakta**. "Chrome mein login form fill karo", "Excel mein column B filter karo" — yeh sab nahi kar sakta. [^9^] Screen ka text padhna aur UI elements se interact karna ek major capability gap hai.

Solution: **mss + Pytesseract** se screen regions ka text extract karo. mss Python ka fastest screen capture library hai — 100+ FPS de sakta hai 500x500 region pe. [^68^] Pytesseract se OCR kar ke text Gemini ko samjha do — "Screen ke top-right corner mein kya likha hai?" ya "Is form mein kya fields hain?". [^68^] Optimization: `OMP_THREAD_LIMIT=1` set karo aur smaller regions capture karo — speed 5x improve hoga.

**PyAutoGUI** se mouse/keyboard control add karo. [^11^] "Click the Submit button", "Type 'Anshuman' in the first field", "Press Ctrl+S" — yeh sab commands PyAutoGUI handle kar sakta hai. Safety ke liye: fail-safe corner (top-left) activate rakho — agar kuch galat ho toh mouse wahan le jao aur script stop ho jayega. [^11^]

Advanced ke liye: **Playwright MCP** integrate karo jo browser ko AI ke liye accessible tree provide karta hai. [^31^] Isse Jarvis browser mein precise navigation kar sakta hai bina brittle CSS selectors ke — accessibility tree se buttons, inputs, links ko identify karta hai. Lekin yeh advanced feature hai, pehle PyAutoGUI basic implement karo.

| Tool | Use Case | Resource Cost | Risk Level |
|------|----------|---------------|------------|
| mss | Screen capture | Very low (CPU only) | None |
| Pytesseract | Text OCR | Medium (set thread limit) | None |
| PyAutoGUI | Mouse/keyboard | Low | Medium (fail-safe needed) |
| Playwright MCP | Browser control | Medium-High | Low (structured access) |

Telegram Bot for Remote Access

Current Problem: **Allow_Mobile_Access.bat sirf local WiFi tak limited hai** — ghar ke bahar se access nahi. [^36^] Real assistant hamesha accessible hona chahiye, chahe tu office mein ho ya travel kar raha ho.

Solution: **python-telegram-bot se Telegram integration** — ek lightweight wrapper jo Jarvis ke commands ko phone se accessible banata hai. [^36^] Implementation: Telegram bot token create karo BotFather se, phir message handlers define karo jo Jarvis ke `/chat` endpoint ko forward karein. Voice notes bhi handle kar sakte ho — Telegram se voice download kar ke STT pipeline mein daal do.

**Cloudflare Tunnel** (free) se full remote access banao bina port forwarding ke. [^54^] `cloudflared tunnel create jarvis` → public hostname add karo → `https://jarvis-yourname.cfargotunnel.com` se kisi bhi network se access. [^57^] Yeh secure bhi hai — no exposed IP, automatic SSL, aur outbound-only connection hai.

Telegram bot commands:
- `/start` — Menu with quick actions
- `/chat <message>` — Text conversation with Jarvis
- `/voice` — Send voice note, Jarvis responds
- `/status` — System stats (CPU, RAM, uptime)
- `/screenshot` — Current screen capture
- `/lock` — Lock workstation

```python
from telegram import Update, KeyboardButton, ReplyKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, filters

async def start(update: Update, context):
    buttons = [[KeyboardButton("💬 Chat"), KeyboardButton("📊 Status")],
               [KeyboardButton("📸 Screenshot"), KeyboardButton("🔒 Lock")]]
    await update.message.reply_text("Jarvis Online. Command?", 
                                     reply_markup=ReplyKeyboardMarkup(buttons))

async def handle_message(update: Update, context):
    user_msg = update.message.text
    # Forward to Jarvis /chat endpoint
    response = requests.post("http://localhost:8000/chat", json={"message": user_msg})
    await update.message.reply_text(response.json()["reply"])

app = Application.builder().token(os.getenv("TELEGRAM_BOT_TOKEN")).build()
app.add_handler(CommandHandler("start", start))
app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
app.run_polling()
```

Advanced Features (Month 2+)

Wake Word Detection ("Hey Jarvis")

Current Problem: **Mic button dabana padta hai** — always-listening nahi hai. Real voice assistant ke liye wake word essential hai.

Solution: **Porcupine by Picovoice** — free tier mein custom wake words train kar sakte ho. [^67^] "Hey Jarvis" ya "OK Jarvis" train karo, bas **AccessKey** free mein le lo Picovoice Console se. [^69^] Windows pe native support hai, Python SDK available hai, aur resource usage negligible hai. [^74^]

Alternative: **OpenWakeWord** — fully open-source, **sub-100KB models**, Raspberry Pi pe real-time chalta hai. [^72^] Custom wake words 20+ languages mein train kar sakte ho. [^75^] Agar fully offline chahiye toh yeh better option hai.

Wake word detect hone pe: (1) UI orb glow animation trigger, (2) STT pipeline activate, (3) 10-second listening window open. Timeout ke baad wapas sleep mode. [^74^]

| Engine | Model Size | Offline | Custom Wake Words | Free Tier |
|--------|-----------|---------|-------------------|-----------|
| Porcupine | ~KBs | Yes | Yes (Picovoice Console) [^67^] | 3 users free |
| OpenWakeWord | <100KB | Yes | Yes (20+ languages) [^72^] | Fully open-source |
| Snowboy | ~KBs | Yes | Yes | Discontinued |

Offline TTS/STT (Privacy Mode)

Current Problem: **Edge TTS aur Google STT cloud-dependent hain** — bina internet ke voice features dead hain. Privacy-conscious users ke liye offline mode essential hai.

Solution: **Piper TTS** — neural TTS jo sirf **67MB per language** hai, CPU pe real-time chalta hai, 35+ languages support karta hai (Hindi bhi). [^5^] Quality Edge TTS se thodi kam hai lekin perfectly intelligible hai. [^10^] `pip install piper-tts` aur `echo "Hello" | piper -m en_US-lessac-medium -f output.wav` — itna simple.

**Vosk STT** — offline speech recognition, **50MB per language model**, 20+ languages including Hindi. [^21^] Streaming API hai jo real-time transcription deta hai. Google STT se accuracy thodi kam hai lekin offline hone ka benefit bada hai.

**Whisper Tiny** (39MB) ya **Whisper Base** (142MB) via **whisper.cpp** — best accuracy offline mein. [^70^] whisper.cpp C/C++ implementation hai jo Python/PyTorch dependency nahi rakhta. [^65^] 8GB RAM mein tiny/base comfortably chalenge. [^66^]

Offline mode toggle: Settings mein ek "Privacy Mode" switch — on karne pe cloud TTS/STT disable ho jayenge aur local engines activate ho jayenge. UI mein badge dikhne do.

| Engine | Type | Size | Quality | Speed | Best For |
|--------|------|------|---------|-------|----------|
| Piper TTS | Neural | 67MB [^5^] | Good (7.5/10) | Real-time CPU | Offline TTS |
| Vosk STT | HMM/DNN | 50MB [^21^] | Fair (6.5/10) | Real-time | Offline STT |
| Whisper Tiny | Transformer | 39MB [^70^] | Good (7/10) | Fast CPU | Accurate offline |
| Edge TTS (current) | Neural Cloud | 0 | Very Good (8.5/10) | Real-time | Default online |
| Google STT (current) | Cloud API | 0 | Very Good (8/10) | Real-time | Default online |

Browser Extension + Page Intelligence

Current Problem: **Jarvis browser ke andar nahi dekh sakta** — user koi webpage padh raha hai, uska context nahi hai. "Is page ka summary do", "Is article ke main points batao" — yeh nahi kar sakta.

Solution: **Chrome extension** banao jo active tab ka text extract kar ke Jarvis ke `/chat` endpoint ko bheje. [^19^] Mozilla Readability library use karo jo article content clean kar deta hai — ads, navigation, sidebar hata ke sirf readable text rakhta hai. [^20^] Extension mein: (1) Page summary button, (2) "Ask Jarvis about this page" sidebar, (3) Selected text ko explain karo, (4) Form auto-fill suggestion.

Extension se Jarvis backend ko POST karo:
```json
{
  "question": "What is this page about?",
  "context": {
    "url": "https://example.com",
    "title": "Page Title",
    "textContent": "Extracted article text..."
  }
}
```

Knowledge Graph + Personal Wiki

Current Problem: **Memory sirf key-value pairs mein hai** — relationships nahi capture hoti. "Ansh ka favorite color blue hai" yaad hai, lekin "Ansh ne blue theme prefer kiya tha apne portfolio website ke liye" — yeh context nahi joda ja sakta.

Solution: **Personal-Graph** library — lightweight knowledge graph jo SQLite + vector embeddings pe based hai. [^34^] Natural language se graph populate hota hai: "Alice is Bob's sister. Bob works at Google." → entities (Alice, Bob, Google) aur relationships (sister-of, works-at) automatically extract ho jati hain. [^34^]

Semantic search bhi support hai: "Who is Alice?" → graph traverse → "Alice is Bob's sister." [^34^] Milvus ya ChromaDB ke saath vector embeddings store kar ke similarity search bhi possible. Personal wiki ban jayega — "Mujhe pichhle mahine ka content calendar summary do" → relevant notes retrieve → Gemini se summarize.

Developer-Focused Superpowers

Git Automation: **gitpython** library se `git status`, `git diff`, `git commit`, `git push` commands automate karo. [^44^] AI-generated commit messages ke liye: `git diff` ko Gemini ko bhejo, woh Conventional Commits format mein message generate karega. [^38^] "feat(auth): add OAuth2 login endpoint" — aise professional commit messages.

Code Understanding: Project folder ko **vector DB mein ingest** karo — `.py`, `.js`, `.md` files ke chunks store karo. [^26^] Phir poochho: "Is project mein API rate limiting kahan implement hua hai?" → semantic search → relevant code snippets → Gemini se explanation. RAG for code — yeh developer productivity 10x kar deta hai.

Workflow Automation (n8n Integration)

**n8n** — open-source workflow automation jo 400+ integrations ke saath aata hai. [^40^] Jarvis ke saath integrate kar ke: (1) Zapier-style automations banao, (2) Multi-step workflows trigger karo, (3) AI agent nodes use karo. [^41^] Self-hosted free hai, teri machine pe Docker mein chal sakta hai.

Example workflows: "New email from client → AI classify → If urgent → Telegram alert → Add to calendar → Send acknowledgment". [^41^] Yeh sab n8n ke visual builder mein bina code ke bana sakte ho — Jarvis se voice command trigger ho sakta hai: "Jarvis, email automation workflow chalao".

MCP Protocol Integration

**Model Context Protocol (MCP)** — Anthropic ka open standard jo AI tools ko standardize karta hai. [^42^] 25,000 GitHub stars in 3 months. Agar Jarvis ke tools MCP-compatible banaye, toh woh Claude, Cursor, VS Code Copilot — kisi ke saath bhi kaam kar sakte hain. [^42^] Future-proofing ke liye important — MCP 2026 ka sabse fast-growing developer protocol hai. [^47^]

MCP server banane mein: har tool ko JSON schema mein define karo, docstrings clear likho, aur stdio/SSE transport implement karo. [^47^] Jarvis ka existing tool ecosystem (17 tools) MCP mein wrap karna relatively easy hai — ek adapter layer likhni padegi.

Smart Home Integration (MQTT + Home Assistant)

**MQTT protocol** se smart home devices connect karo. [^24^] Home Assistant ke saath integration: lights on/off, AC temperature, plugs control — sab Jarvis se voice command se. **paho-mqtt** Python library se simple publisher/subscriber model implement karo.

Desktop se IoT bridge: Jarvis MQTT broker se connected rahe, aur voice commands ko MQTT messages mein convert kare. "Jarvis, lights off karo" → MQTT publish → Home Assistant → lights off. Yeh teri existing 8GB machine pe easily chalega — MQTT negligible resources use karta hai.

Implementation Roadmap

| Phase | Timeline | Features | Effort | Impact |
|-------|----------|----------|--------|--------|
| **Phase 1: Critical Fixes** | Week 1-2 | Smart quota fallback, Brave Search API, retry logic | Low | **Highest** — kills annoying loop |
| **Phase 2: Memory + Brain** | Week 3-4 | ChromaDB vector memory, semantic recall, doc ingestion | Medium | **High** — Jarvis "yaad" karega |
| **Phase 3: Eyes + Hands** | Week 5-6 | Screen OCR (mss+Tesseract), PyAutoGUI automation | Medium | **High** — desktop control |
| **Phase 4: Voice + Remote** | Week 7-8 | Telegram bot, Cloudflare Tunnel, wake word (Porcupine) | Low-Med | **High** — always accessible |
| **Phase 5: Polish** | Month 2 | Offline TTS/STT, browser extension, sentiment analysis | Medium | **Medium** — privacy + UX |
| **Phase 6: Advanced** | Month 3+ | Knowledge graph, n8n workflows, MCP protocol, smart home | High | **Medium-High** — ecosystem |

Architecture Diagram (Enhanced Jarvis)

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           JARVIS 2.0 ARCHITECTURE                           │
├─────────────────────────────────────────────────────────────────────────────┤
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐    │
│  │  Piper   │  │  Vosk    │  │ Porcupine│  │  Edge    │  │  Google  │    │
│  │TTS (Off) │  │STT (Off) │  │Wake Word │  │TTS (Def) │  │STT (Def) │    │
│  └────┬─────┘  └────┬─────┘  └────┬─────┘  └────┬─────┘  └────┬─────┘    │
│       │             │             │             │             │           │
│  ┌────┴─────────────┴─────────────┴─────────────┴─────────────┴─────┐    │
│  │                         VOICE LAYER                                │    │
│  └──────────────────────────────────────────────────────────────────┘    │
│                              │                                           │
│  ┌───────────────────────────┴──────────────────────────────────────┐    │
│  │                         JARVIS CORE (engine.py)                  │    │
│  │  ┌────────────┐  ┌────────────┐  ┌──────────────────────────┐  │    │
│  │  │  Gemini    │  │  Ollama    │  │  Rule-Based (Offline)    │  │    │
│  │  │(Primary)   │→←→│(Fallback)  │→←→│  Intent Router           │  │    │
│  │  │ 17 Tools   │  │phi3:mini   │  │  Regex + Local Cmds      │  │    │
│  │  └────────────┘  └────────────┘  └──────────────────────────┘  │    │
│  └──────────────────────────────────────────────────────────────────┘    │
│       │              │              │                                     │
│  ┌────┴──────┐  ┌────┴──────┐  ┌────┴──────┐  ┌──────────────────┐     │
│  │  Brave    │  │  Jina     │  │  ChromaDB │  │  Personal-Graph  │     │
│  │  Search   │  │  Reader   │  │ + MiniLM  │  │  (Knowledge)     │     │
│  │  API      │  │  API      │  │  Vector   │  │  Graph          │     │
│  └───────────┘  └───────────┘  │  Memory   │  └──────────────────┘     │
│                                └───────────┘                            │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌────────┐    │
│  │  mss +   │  │ PyAuto-  │  │  n8n     │  │ Telegram │  │  MQTT  │    │
│  │Tesseract │  │   GUI    │  │ Workflows│  │   Bot    │  │  IoT   │    │
│  │   OCR    │  │  Control │  │          │  │  Remote  │  │ Bridge │    │
│  └──────────┘  └──────────┘  └──────────┘  └──────────┘  └────────┘    │
│                                                                         │
│  ┌──────────────────────────────────────────────────────────────────┐   │
│  │              PROACTIVE LAYER (APScheduler)                       │   │
│  │  Calendar checks │ Reminders │ System health │ News watcher     │   │
│  └──────────────────────────────────────────────────────────────────┘   │
│                                                                         │
│  ┌──────────────────────────────────────────────────────────────────┐   │
│  │                         UI LAYER                                 │   │
│  │  jarvis-ui.html │ Chrome Extension │ Telegram │ Focus Mode       │   │
│  └──────────────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────────┘
```

Resource Budget for 8GB RAM Machine

| Component | RAM Usage | When Active | Notes |
|-----------|-----------|-------------|-------|
| Windows OS | ~2.5 GB | Always | Baseline |
| Browser (Chrome) | ~1.5 GB | Often | Multiple tabs |
| Jarvis Server (FastAPI) | ~200 MB | Always | Lean |
| Gemini API calls | 0 (cloud) | On demand | No local RAM |
| Ollama phi3:mini | ~2.5 GB | Fallback mode | Only when needed |
| ChromaDB + MiniLM | ~600 MB | On demand | Vector memory |
| Piper TTS (offline) | ~100 MB | When speaking | 67MB model |
| Vosk STT (offline) | ~80 MB | When listening | 50MB model |
| PyAutoGUI + OCR | ~200 MB | On command | Temporary |
| Telegram Bot | ~50 MB | Always running | Polling mode |
| APScheduler | ~30 MB | Always | Background thread |
| **Total Peak** | **~7.5 GB** | **Worst case** | **Still under 8GB** |
| **Typical Usage** | **~4-5 GB** | **Normal operation** | **Comfortable** |

Yeh budget dikhata hai ki saare enhancements ek saath activate hone pe bhi 8GB RAM handle kar sakta hai. Ollama fallback sirf tab activate hota hai jab Gemini fail ho, toh typical usage mein RAM comfortable rahega.

Top 10 Recommendations Summary

| # | Feature | Problem Solved | Implementation | Priority |
|---|---------|---------------|----------------|----------|
| 1 | **Smart Quota Fallback** | 429 loop kill | Ollama auto-switch + rule-based | **P0 — Week 1** |
| 2 | **Brave Search API** | Shallow web search | Replace DDG scraping | **P0 — Week 1** |
| 3 | **ChromaDB Vector Memory** | No semantic recall | all-MiniLM + ChromaDB | **P1 — Week 3** |
| 4 | **APScheduler Proactive** | Only reactive | Calendar/reminder/health checks | **P1 — Week 3** |
| 5 | **Screen OCR (mss+Tesseract)** | Can't see screen | Region capture + text extract | **P1 — Week 5** |
| 6 | **PyAutoGUI Control** | Can't click/type | Mouse/keyboard automation | **P1 — Week 5** |
| 7 | **Telegram Bot Remote** | Local WiFi only | python-telegram-bot + CF Tunnel | **P1 — Week 7** |
| 8 | **Piper TTS Offline** | Cloud dependency | 67MB neural TTS | **P2 — Month 2** |
| 9 | **Vosk STT Offline** | Cloud dependency | 50MB offline STT | **P2 — Month 2** |
| 10 | **Wake Word (Porcupine)** | Must click mic | "Hey Jarvis" trigger | **P2 — Month 2** |

Final Thoughts

Teri Jarvis ki foundation genuinely solid hai — FastAPI backend, dual-AI brain, 17 tools, aur voice system. Deepseek ne sahi identify kiya tha do cracks: **quota loop** aur **search depth**. Yeh report un do ko fix karne ke saath 15+ additional enhancements deti hai jo teri machine pe actually chalengi.

Key principle yeh rakhna: **Har feature ko offline-first soch ke banao**. Cloud APIs (Gemini, Brave Search) primary hain, lekin har ek ka local fallback hona chahiye. Agar internet down ho, toh Jarvis chup nahi baithna chahiye — Ollama bole, Piper bole, Vosk sune, rule-based commands chale.

Shuru karne ka best order: Week 1 mein quota fix + Brave Search (2 din ka kaam, immediate relief). Week 2-3 mein ChromaDB memory (ek weekend project). Uske baad dheere dheere baaki features add karte jao. 3 mahine mein tera Jarvis ekdum **Iron Man level ka proactive partner** lagega — na ki sirf command executor.
