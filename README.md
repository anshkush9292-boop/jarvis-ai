<div align="center">

<img src="assets/jarvis-banner.png.svg" width="100%" alt="Jarvis"/>

# J.A.R.V.I.S

Just A Rather Very Intelligent System

[![Python](https://img.shields.io/badge/Python_3.11+-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://python.org)
[![Gemini](https://img.shields.io/badge/Google_Gemini-FF6F00?style=for-the-badge&logo=google&logoColor=white)](https://deepmind.google/gemini)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![Edge TTS](https://img.shields.io/badge/Edge_TTS-0078D4?style=for-the-badge&logo=microsoft&logoColor=white)](https://github.com/rany2/edge-tts)
[![License](https://img.shields.io/badge/License-MIT-red?style=for-the-badge)](LICENSE)
[![JavaScript](https://img.shields.io/badge/JavaScript-F7DF1E?style=for-the-badge&logo=javascript&logoColor=black)](https://developer.mozilla.org/en-US/docs/Web/JavaScript)
[![HTML5](https://img.shields.io/badge/HTML5-E34F26?style=for-the-badge&logo=html5&logoColor=white)](https://developer.mozilla.org/en-US/docs/Web/HTML)

</div>

<br>

<div align="center">

This is not just a chatbot. It is your personal AI system.
Just speak, and it is done.

</div>

<br>

## What is Jarvis?

I genuinely tried to build the Jarvis that Tony Stark had. Talk to it using your voice, control your PC, let it see your screen, remind you of meetings, and read documents all in one place. It runs on Google Gemini AI with real time web search. And it keeps getting upgraded all the time.

<br>

## Top Features

🧠 Deep Thinking: Google Gemini AI core with real time web search
🎙️ Voice First: Just speak and it gets done using STT and Microsoft Aria Neural TTS
💾 Memory System: Short term and long term dual memory using JSON and SQLite FTS5
💻 PC Control: Open apps, set volume, and lock the screen using just your voice
👁️ Screen Vision: Jarvis can look at your screen and explain errors to you
⚡ Real Time Streaming: Runs on WebSockets so responses type out instantly
📅 Proactive Alerts: Jarvis reminds you before a meeting even starts
🎬 Cinematic Boot: Matrix rain, glitch animations, and hacking terminals on startup
📄 Document Reader: Drop a PDF or invoice and Jarvis will summarize it (Coming Soon)
🌤️ Live Data Panels: Weather, Calendar, News, and PC Health all live

<br>

## First impressions

> The startup features a Matrix rain animation. Terminal lines type out one by one. The JARVIS name appears with a glitch effect. Then the entire system fades in.

> Say "Jarvis open Spotify" and Spotify launches.

> Say "Do I have any meetings today?" and it checks your calendar to tell you.

> Say "What is the error on this screen?" and it takes a screenshot, analyzes it with Gemini, and explains it.

<br>

## Tech Stack

Layer | Technology
AI Core | Google Gemini API with Web Search
Backend | Python 3.11 + FastAPI + Uvicorn
Real Time Chat | WebSocket streaming
Voice Input | speech_recognition
Voice Output | edge-tts Microsoft Aria Neural
Memory | JSON + SQLite FTS5
PC Control | pycaw + ctypes + subprocess
Screen Vision | mss + Gemini Vision
Brightness | screen-brightness-control
Frontend | Vanilla HTML + CSS + JavaScript
Calendar | Google Calendar API
Weather | OpenWeatherMap API

<br>

## Project Structure

jarvis/
├── server.py Main FastAPI backend
├── jarvis-ui.html Frontend UI
├── Start_Jarvis.bat One click launcher
├── core/
│ ├── engine.py Gemini AI core and intent detection
│ ├── proactive.py Background scheduler for alerts
│ └── camera_diagnostic.py Screen vision module
├── memory/
│ └── manager.py Dual memory system
├── voice/
│ ├── stt.py Speech to Text
│ └── tts.py Text to Speech
└── requirements.txt

<br>

## How to set it up

What you need: Windows 10 or 11, Python 3.11+, a microphone, and a free Gemini API key from aistudio.google.com.

Step 1: Clone the repo

```bash
git clone https://github.com/yourusername/jarvis-ai.git
cd jarvis-ai
```

Step 2: Install dependencies

```bash
pip install -r requirements.txt
```

Step 3: Create a .env file in the root folder

GEMINI_API_KEY=your_gemini_api_key_here
WEATHER_API_KEY=your_openweathermap_key_here
GOOGLE_CALENDAR_CREDENTIALS=path/to/credentials.json

Step 4: Launch it

```bash
Start_Jarvis.bat
```

It will open in your browser at http://localhost:8000

<br>

## Voice Commands

"Jarvis open Chrome" launches Chrome

"Set volume to 40 percent" adjusts system volume

"Mute it" mutes the audio

"Lock the screen" locks Windows

"Put the PC to sleep" activates sleep mode

"Set brightness to 60 percent" dims the screen

"Any meetings today?" checks your calendar

"What is happening on this screen?" activates screen vision

"Summarize this PDF" triggers the document reader

"Remember that I prefer dark mode" saves it to long term memory

For everything else, Gemini will answer using web search.

<br>

## What is coming next

Hand gesture control via MediaPipe to spin the orb with your hands

Android device control via ADB to control your phone using your voice

Spotify and media controller panel

Wake word activation so it listens when you say Hey Jarvis

Advanced memory that automatically summarizes and remembers your preferences

<br>

## If you like the project

Please leave a star. It provides a lot of motivation and helps others discover the project.

<br>

<div align="center">

Made by Anshuman

</div>
