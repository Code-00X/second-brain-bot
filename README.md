# Marie — Smart Inbox & Second Brain

**Marie** is a personal "Second Brain" and smart inbox system (themed after *Marie* from *Skullgirls*). It combines a private Telegram bot for effortless capture (text, links, and images) with a 3-layer classification pipeline and a responsive dark-mode **FastAPI** web dashboard for organizing your archive.

---

## ✨ Key Features

- **Multi-Format Capture:** Send plain text notes, URLs (including Spotify links), or photos with captions directly to the Telegram bot.
- **3-Layer Hybrid Classification:**
  1. **Deterministic Rules:** Instant tagging via hashtags (`#music`, `#todo`, `#shopping`, `#general`) and known URL patterns.
  2. **Gemini AI:** Structured JSON classification (`gemini-3.5-flash-lite` by default) for ambiguous notes and links.
  3. **DuckDuckGo Enrichment:** Context lookup via `duckduckgo-search` when encountering unfamiliar terms, falling back to interactive Telegram inline buttons if uncertainty remains.
- **Web Dashboard (`marie-web`):** Dark-mode responsive interface built with FastAPI to browse, filter by category, reorder items, edit, or delete entries and uploaded images.
- **Shared Storage Architecture:** Both the bot and the web server share a single SQLite database (`WAL` mode) and image uploads directory.

---

## 🛠️ Tech Stack

- **Language:** Python 3.11
- **Bot Framework:** `python-telegram-bot`
- **Web Backend:** FastAPI + Uvicorn
- **AI & Search:** `google-genai`, `duckduckgo-search`, `Pillow`
- **Database:** SQLite3 (WAL mode)
- **Containerization:** Docker & Docker Compose (single shared image for bot + web)

---

## 📁 Project Structure

```text
Marie/
├── bot.py                  # Telegram bot entry point & interactive handlers
├── web.py                  # FastAPI web server & REST API endpoints
├── classifier.py           # 3-layer classifier (Rules -> Gemini -> DuckDuckGo)
├── database.py             # SQLite WAL database & uploads management
├── marie_quotes.py         # Character quote bank
├── requirements.txt        # Python dependencies
├── Dockerfile              # Shared container image for bot & web
├── .env.example            # Environment variable template
├── templates/
│   └── index.html          # Dark-mode responsive web dashboard
└── systemd/                # Optional systemd service unit templates
```

---

## 🚀 Quick Deployment (Docker)

1. **Configure environment variables:**
   ```bash
   cp .env.example .env
   ```
   Fill in `TELEGRAM_BOT_TOKEN`, `TELEGRAM_USER_ID`, and `GEMINI_API_KEY`.

2. **Build and run with Docker:**
   ```bash
   docker build -t telegrambots-marie .

   # Start the Telegram bot
   docker run -d \
     --name marie \
     --restart unless-stopped \
     --env-file .env \
     -v ./data:/app/data \
     telegrambots-marie python3 bot.py

   # Start the FastAPI web dashboard (port 8000)
   docker run -d \
     --name marie-web \
     --restart unless-stopped \
     --env-file .env \
     -v ./data:/app/data \
     -p 8000:8000 \
     telegrambots-marie uvicorn web:app --host 0.0.0.0 --port 8000
   ```
   Or via Docker Compose:
   ```bash
   docker compose up -d --build marie marie-web
   ```

---

## 🤖 Telegram Commands

| Command | Description |
|---|---|
| `/start` | Main menu and quick options |
| `/inbox` | Browse all entries in the archive |
| `/music`, `/todo`, `/shopping`, `/general`, `/unclassified` | Filter entries by category |
| `/search <query>` | Search across saved items |
| `/stats` | View archive statistics |
| `/quote` | Display a random character quote |
| `/help` | Show command reference |
