<div align="center">

<img src="assets/jarvis-banner.svg" width="100%" alt="Jarvis"/>

# J.A.R.V.I.S

Just A Rather Very Intelligent System

[![Python](https://img.shields.io/badge/Python_3.11+-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://python.org)
[![Gemini](https://img.shields.io/badge/Google_Gemini-FF6F00?style=for-the-badge&logo=google&logoColor=white)](https://deepmind.google/gemini)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![Edge TTS](https://img.shields.io/badge/Edge_TTS-0078D4?style=for-the-badge&logo=microsoft&logoColor=white)](https://github.com/rany2/edge-tts)
[![License](https://img.shields.io/badge/License-MIT-red?style=for-the-badge)](LICENSE)

</div>

---

<div align="center">

Yeh sirf ek chatbot nahi hai. Yeh aapka personal AI system hai.
Bolo, aur ho jaata hai.

</div>

---

## Jarvis kya hai?

Sach mein wahi Jarvis banane ki koshish ki hai jo Tony Stark ke paas tha. Voice se baat karo, PC control karo, screen dekhe, meetings yaad dilaye, documents padhe — sab kuch ek jagah. Google Gemini AI pe chalta hai, real-time web search ke saath. Aur har baar upgrade hota rehta hai.

---

## Top Features

🧠 Deep Thinking Google Gemini AI core with real-time web search
🎙️ Voice First Bol do, ho jaata hai — STT + Microsoft Aria Neural TTS
💾 Memory System Short-term + Long-term dual memory (JSON + SQLite FTS5)
💻 PC Control Apps kholo, volume set karo, screen lock karo — voice se
👁️ Screen Vision Jarvis aapki screen dekh ke errors explain karta hai
⚡ Real-Time Streaming WebSocket pe chalta hai — response instantly type hota hai
📅 Proactive Alerts Meeting aane se pehle Jarvis khud remind karta hai
🎬 Cinematic Boot Matrix rain, glitch animation, hacking terminal on startup
📄 Document Reader PDF ya invoice dalo, Jarvis summarize kar dega (Coming Soon)
🌤️ Live Data Panels Weather, Calendar, News, PC Health — sab live

---

## Pehli nazar mein kaisa dikhta hai

> Startup pe Matrix rain animation hoti hai. Terminal lines ek ek karke type hoti hain. JARVIS ka naam glitch effect ke saath aata hai. Phir pura system fade in hota hai.

> Bolo "Jarvis, open Spotify" — Spotify khul jaata hai.

> Bolo "Koi meeting hai aaj?" — Calendar check karke bata deta hai.

> Bolo "Is screen pe kya error hai?" — Screenshot leta hai, Gemini se analyze karke samjha deta hai.

---

## Tech Stack

Layer | Technology
AI Core | Google Gemini API with Web Search
Backend | Python 3.11 + FastAPI + Uvicorn
Real-Time Chat | WebSocket streaming
Voice Input | speech_recognition
Voice Output | edge-tts — Microsoft Aria Neural
Memory | JSON + SQLite FTS5
PC Control | pycaw + ctypes + subprocess
Screen Vision | mss + Gemini Vision
Brightness | screen-brightness-control
Frontend | Vanilla HTML + CSS + JavaScript
Calendar | Google Calendar API
Weather | OpenWeatherMap API

---

## Project Structure

jarvis/
├── server.py Main FastAPI backend
├── jarvis-ui.html Frontend UI
├── Start_Jarvis.bat One click launcher
├── core/
│ ├── engine.py Gemini AI core + intent detection
│ ├── proactive.py Background scheduler for alerts
│ └── camera_diagnostic.py Screen vision module
├── memory/
│ └── manager.py Dual memory system
├── voice/
│ ├── stt.py Speech to Text
│ └── tts.py Text to Speech
└── requirements.txt

---

## Setup kaise karein

Kya chahiye: Windows 10 ya 11, Python 3.11+, microphone, aur ek free Gemini API key jo aistudio.google.com se milti hai.

Step 1 — Repo clone karo

```bash
git clone https://github.com/yourusername/jarvis-ai.git
cd jarvis-ai
```

Step 2 — Dependencies install karo

```bash
pip install -r requirements.txt
```

Step 3 — Root folder mein .env file banao

GEMINI_API_KEY=your_gemini_api_key_here
WEATHER_API_KEY=your_openweathermap_key_here
GOOGLE_CALENDAR_CREDENTIALS=path/to/credentials.json

Step 4 — Launch karo

```bash
Start_Jarvis.bat
```

Browser mein khulega at http://localhost:8000

---

## Voice Commands

"Jarvis, open Chrome" — Chrome launch hoga

"Set volume to 40 percent" — System volume adjust hoga

"Mute karo" — Audio mute hoga

"Lock the screen" — Windows lock hoga

"PC ko sleep pe daal do" — Sleep mode

"Brightness 60 percent karo" — Screen dim hogi

"Aaj koi meeting hai?" — Calendar check hoga

"Is screen pe kya chal raha hai?" — Screen vision activate hogi

"Yeh PDF summarize karo" — Document reader kaam karega

"Remember that I prefer dark mode" — Long term memory mein save hoga

Aur baaki sab ke liye Gemini web search ke saath jawab dega

---

## Kya kya aane wala hai

Hand gesture control via MediaPipe — haath se orb spin karo

Android device control via ADB — phone ko voice se control karo

Spotify aur media controller panel

Wake word activation — "Hey Jarvis" bolne pe sun ne lage

Advanced memory jo khud summarize kare aur preferences yaad rakhe

---

## Agar project achha laga

Star dedo — bahut motivation milta hai aur dusron tak bhi pahunchega.

---

<div align="center">

Made by Anshuman

</div>
