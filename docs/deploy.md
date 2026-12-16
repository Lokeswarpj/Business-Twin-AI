# Deploying Paytm Business Twin AI (100% Free Split Hosting)

This project is cleanly segregated into `backend/` and `frontend/`, ready for **always-instant free hosting**:
- **Backend (`backend/`)** → **Render Free Python Web Service** (via [render.yaml](../render.yaml))
- **Frontend (`frontend/`)** → **Vercel** (zero-sleep global CDN, [frontend/vercel.json](../frontend/vercel.json)) or a **Hugging Face Static Space** (free without HF PRO)

When a visitor opens the instant Landing Page, it silently pings `/api/health` in the background so the Render backend wakes automatically while they read.

---

## Step 1: Deploy Backend on Render (Free Python Blueprint)

1. Open https://dashboard.render.com/blueprints and sign in with GitHub.
2. Click **New Blueprint Instance** → choose **`Lokeswarpj/Business-Twin-AI`** → **Apply**.
3. Render reads [render.yaml](../render.yaml), builds from `backend/`, runs migrations, seeds `60` synthetic merchants, trains `hgb-demand-v1.0`, and exposes your HTTPS API URL (e.g. `https://paytm-business-twin-ai-api.onrender.com`).
4. Verify `/api/health` returns `200 OK` with `db_ready: true` and `model_ready: true`.

> **Tip — Prevent Render cold starts during judging:** Create a free 10-minute monitor on https://uptimerobot.com pointing to `https://<your-render-url>/api/health`. Render's free 750 hrs/month keeps one service awake 24/7.

---

## Step 2A: Deploy Frontend on Vercel (Recommended — Zero-Sleep CDN)

1. Open https://vercel.com/new and import **`Lokeswarpj/Business-Twin-AI`**.
2. Set **Root Directory** to **`frontend`**.
3. Add Environment Variable:
   - `VITE_API_BASE_URL` = `https://<your-render-url>` *(no trailing slash)*
4. Click **Deploy** — Vercel builds `frontend/dist` and applies [frontend/vercel.json](../frontend/vercel.json) SPA routing.

---

## Step 2B: Alternative — Deploy Frontend on Hugging Face Static Space (Free)

Static Spaces on Hugging Face are free without HF PRO:
1. Build locally with your Render URL:
   ```powershell
   cd frontend
   $env:VITE_API_BASE_URL="https://<your-render-url>"
   npm.cmd run build
   ```
2. Upload the contents of `frontend/dist/` (plus a `README.md` with `sdk: static` YAML frontmatter) to a Hugging Face Static Space.

---

### Cross-Origin Cookie Note
- [render.yaml](../render.yaml) enables `COOKIE_SECURE=true`, `COOKIE_SAMESITE=none`, and `CORS_ORIGIN_REGEX=^https://([a-z0-9-]+\.vercel\.app|[a-z0-9-]+\.hf\.space)$` so cross-origin `HttpOnly` sessions + CSRF work seamlessly in standard browsers (Chrome, Edge, Firefox).
- *(Safari's "Prevent cross-site tracking" setting blocks third-party cookies between separate domains — for Safari-first judging, test in Chrome/Edge or serve on a custom subdomain.)*
