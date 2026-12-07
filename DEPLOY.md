# 24/7 Cloud Deployment Guide — BiblioPulse

This project is packaged as a **single unified Docker container**: FastAPI serves both the **React SPA (`frontend/dist`)** and the **Search & Crawler API (`/api/*`)** on one port, backed by a persistent **SQLite FTS5** database.

On first boot on a fresh cloud volume (`/data`), the container automatically copies your **1,068 pre-indexed Pakistani & Global books** (`backend/books_index.db`) into `/data/books_index.db` so your live site has instant data from second one.

---

## Option A: Deploy on Railway (Recommended — Fastest 24/7 Setup)

1. Push this folder to a **GitHub repository** (Git is already initialized in this folder):
   ```powershell
   cd C:\Users\Admin\.gemini\antigravity\scratch\book-search-engine
   git remote add origin https://github.com/<your-username>/bibliopulse-book-search.git
   git push -u origin main
   ```
2. Go to [railway.com](https://railway.com) -> **New Project** -> **Deploy from GitHub Repo** and select your repository (`railway.json` and `Dockerfile` are detected automatically).
3. Click your deployed service -> **Volumes** -> **Add Volume** and mount it at **`/data`** (this keeps newly collected books permanently across redeploys).
4. Go to **Settings -> Networking -> Generate Domain** to get your public 24/7 `https://...up.railway.app` link (or connect your custom `.pk` / `.com` domain).
5. *(Optional)* In **Variables**, add `ADMIN_CRAWL_KEY=your-secret-pin` if you want only yourself to run manual bulk crawls while visitors enjoy unlimited book searching.

---

## Option B: Deploy on Render.com (`render.yaml` Blueprint)

1. Push this repository to GitHub.
2. Go to [dashboard.render.com](https://dashboard.render.com) -> **New +** -> **Blueprint** and select your repo.
3. Render reads `render.yaml` automatically, builds the `Dockerfile`, attaches a `1 GB` persistent disk at `/data`, and gives you a 24/7 `https://bibliopulse-book-search.onrender.com` URL.
   *(Note: Use Render's Starter plan `$7/mo` for persistent disk + 24/7 zero-sleep uptime.)*

---

## Option C: Deploy on Fly.io (`fly.toml` — Singapore `sin` Region, Low Latency to Pakistan)

1. Install Fly CLI: `winget install Fly.Flyctl`
2. Log in and launch from the project root:
   ```powershell
   cd C:\Users\Admin\.gemini\antigravity\scratch\book-search-engine
   fly auth login
   fly launch --copy-config --no-deploy
   fly volumes create bibliopulse_data --region sin --size 1
   fly deploy
   ```
   Your site goes live 24/7 at `https://bibliopulse-book-search.fly.dev` (`auto_stop_machines = "off"` is already configured in `fly.toml`).

---

## Local Unified Single-Port Production Test (Windows)
You can test the exact single-port production mode locally anytime:
```powershell
cd C:\Users\Admin\.gemini\antigravity\scratch\book-search-engine\frontend
npm run build

cd ..\backend
.\.venv\Scripts\uvicorn.exe main:app --host 0.0.0.0 --port 8000
```
Then open **http://127.0.0.1:8000** — both the React frontend and FastAPI backend run together on port `8000`!
