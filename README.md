# 🌌 Nova Stream

[![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.100+-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pyrogram](https://img.shields.io/badge/Pyrogram-2.0+-26A5E4?style=for-the-badge&logo=telegram&logoColor=white)](https://docs.pyrogram.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg?style=for-the-badge)](https://opensource.org/licenses/MIT)

**Nova Stream** is a premium, self-hosted private cinema that transforms your Telegram cloud storage into a high-end streaming service. It features a sleek, cinematic web interface and a powerful backend capable of on-the-fly video remuxing for instant browser playback.

---

## ✨ Key Features

- 🚀 **Real-time Streaming**: Stream large video files directly from Telegram without waiting for full downloads.
- 🎬 **On-the-fly Remuxing**: Instant MKV to MP4 conversion using FFmpeg for native browser support.
- 🤖 **Auto-Indexing Bot**: Simply forward a file to your bot to instantly add it to your movie library.
- 💎 **Boutique UI**: A modern, responsive dashboard with ambient background effects and interactive cards.
- 🛡️ **Built-in Security**: Integrated rate limiting, safety file-size caps, and host validation.
- 📂 **Smart Caching**: Efficient local caching for frequently watched titles.

---

## 🛠️ Tech Stack

- **Backend**: Python 3.10+, FastAPI
- **TG Client**: Pyrogram (MTProto)
- **Frontend**: Vanilla JS, CSS3 (Modern Glassmorphism)
- **Processing**: FFmpeg
- **Database**: JSON-based Flat File (Lightweight & Portable)

---

## 🚀 Quick Start

### 1. Prerequisites
Ensure you have **Python 3.10+** and **FFmpeg** installed on your system.

### 2. Clone the Repository
```bash
git clone https://github.com/yourusername/nova-stream.git
cd nova-stream
```

### 3. Install Dependencies
```bash
pip install fastapi uvicorn pyrogram tgcrypto python-dotenv
```

### 4. Configure Environment
Create a `.env` file in the root directory:
```env
TG_API_ID=your_api_id
TG_API_HASH=your_api_hash
TG_BOT_TOKEN=your_bot_token
FFMPEG_BIN=ffmpeg # or path to ffmpeg executable
```

### 5. Run the Application
Start the Bot and API simultaneously:
```bash
# Terminal 1: Start the Telegram Bot
python main.py

# Terminal 2: Start the Streaming Server
uvicorn app:app --host 0.0.0.0 --port 8000
```

---

## 📂 Project Structure

```text
├── app.py              # FastAPI Streaming Server & Remuxer
├── main.py             # Telegram Bot for indexing & metadata
├── index.html          # Cinematic Frontend UI
├── movies.json         # Portable movie database
├── mkv_to_webm.py      # Offline conversion utility
└── generate_html.py    # Static UI generator
```

---

## 🛡️ Security & Performance

- **Rate Limiting**: Prevents abuse by limiting requests per IP.
- **Header Validation**: Strict Range header parsing for smooth seeking.
- **Remuxing Logic**: Uses `frag_keyframe` to enable streaming of MKV content without re-encoding, preserving 100% video quality.

---

## 📜 License
Distributed under the MIT License. See `LICENSE` for more information.

---
Built with ♥ for the community.
