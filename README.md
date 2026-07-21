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

![Files](https://img.shields.io/badge/Files-60+-informational?style=flat-square&color=00ff41)
![Version](https://img.shields.io/badge/Version-4.1-informational?style=flat-square&color=00d4ff)
![Platform](https://img.shields.io/badge/Platform-Windows-informational?style=flat-square&color=0078d4)
![Status](https://img.shields.io/badge/Status-Active-success?style=flat-square)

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

| Feature | What it does |
|---|---|
| 🧠 Deep Thinking | Google Gemini AI core with real time web search built in |
| 🎙️ Voice First | Just speak and it gets done STT plus Microsoft Aria Neural TTS |
| 💾 Memory System | Short term and long term dual memory using JSON and SQLite FTS5 |
| 💻 PC Control | Open apps, set volume, lock screen all by voice |
| 👁️ Screen Vision | Jarvis looks at your screen and explains errors in plain language |
| ⚡ Real Time Streaming | WebSocket powered responses stream character by character |
| 📅 Proactive Alerts | Reminds you about meetings before they start, on its own |
| 🎬 Cinematic Boot | Matrix rain, glitch title, hacking terminal every time it starts |
| 📄 Document Reader | Drop a PDF or invoice and Jarvis reads and summarizes it (Coming Soon) |
| 🌤️ Live Data Panels | Weather, Calendar, News, and PC Health updated live |

<br>

## How it works

```text
You speak
  Voice is captured by speech_recognition
    Gemini AI processes your intent with web search
      If PC command FastAPI executes it on Windows
      If question Gemini answers and streams back via WebSocket
        edge-tts speaks the response back to you in Aria Neural voice
          Memory system saves context for next time
```

<br>

## Tech Stack

| Layer | Technology |
|---|---|
| AI Core | Google Gemini API with Web Search |
| Backend | Python 3.11 + FastAPI + Uvicorn |
| Real Time Chat | WebSocket streaming |
| Voice Input | speech_recognition |
| Voice Output | edge-tts Microsoft Aria Neural |
| Memory | JSON + SQLite FTS5 |
| PC Control | pycaw + ctypes + subprocess |
| Screen Vision | mss + Gemini Vision |
| Brightness | screen-brightness-control |
| Frontend | Vanilla HTML + CSS + JavaScript |
| Calendar | Google Calendar API |
| Weather | OpenWeatherMap API |

<br>

## Project Structure

```text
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
```

<br>

## How to set it up

What you need: Windows 10 or 11, Python 3.11+, a microphone, and a free Gemini API key from aistudio.google.com.

1. Clone the repo

```bash
git clone https://github.com/yourusername/jarvis-ai.git
cd jarvis-ai
```

2. Install dependencies

```bash
pip install -r requirements.txt
```

3. Create a .env file in the root folder

```text
GEMINI_API_KEY=your_gemini_api_key_here
WEATHER_API_KEY=your_openweathermap_key_here
GOOGLE_CALENDAR_CREDENTIALS=path/to/credentials.json
```

4. Launch it

```bash
Start_Jarvis.bat
```

It will open in your browser at http://localhost:8000

<br>

## Voice Commands

| Say this | What happens |
|---|---|
| "Jarvis open Chrome" | Chrome launches instantly |
| "Set volume to 60 percent" | System volume adjusts |
| "Mute" | Audio mutes |
| "Lock the screen" | Windows locks immediately |
| "Put PC to sleep" | System goes to sleep |
| "Set brightness to 70 percent" | Screen brightness adjusts |
| "Any meetings today?" | Checks your Google Calendar |
| "What is on my screen?" | Takes screenshot and explains it |
| "Remember I prefer dark mode" | Saves to long term memory |
| Anything else | Gemini answers using live web search |

<br>

## What is coming next

Hand gesture control via MediaPipe to spin the orb with your hands

Android device control via ADB to control your phone using your voice

Spotify and media controller panel

Wake word activation so it listens when you say Hey Jarvis

Advanced memory that automatically summarizes and remembers your preferences

<br>

## If you like the project

If this project helped you or gave you ideas, a star on GitHub means a lot. It helps more people find it.

<br>

<div align="center">

Made by Anshuman

</div>
