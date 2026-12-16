# Deploying Paytm Business Twin AI (Single-Origin HTTPS Container)

Because this application combines **FastAPI**, **scikit-learn (`HistGradientBoostingRegressor`)**, **500-path Monte Carlo simulations**, and **`HttpOnly` + CSRF cookies**, the most reliable zero-cost deployment serves both `/api/*` and the compiled React SPA (`frontend/dist`) from one container defined in [Dockerfile](../Dockerfile).

---

## Option 1: Hugging Face Spaces (Recommended — Free 2 vCPU / 16 GB RAM, No Sleep Timeout)

1. Go to https://huggingface.co/new-space
2. Choose:
   - **Space name:** `business-twin-ai`
   - **SDK:** **Docker** → **Blank**
   - **Visibility:** Public (or Unlisted if submitting privately)
3. Connect or push this GitHub repo (`https://github.com/Lokeswarpj/Business-Twin-AI.git`):
   - **Via Space Settings → Repository secrets / variables** (optional):
     - If judges will view it embedded inside the `huggingface.co/spaces/...` iframe, add Space Variable **`COOKIE_SAMESITE=none`** (already paired with `COOKIE_SECURE=true`).
     - Or share the direct HTTPS Space subdomain (`https://<your-hf-username>-business-twin-ai.hf.space`), which works with both `lax` and `none`.
4. HF Spaces automatically builds `Dockerfile` on port `7860`, seeds the 60 synthetic merchants, trains `hgb-demand-v1.0`, and serves the live app.

---

## Option 2: Render (1-Click Docker Blueprint from GitHub)

1. Go to https://dashboard.render.com/blueprints
2. Click **New Blueprint Instance** → connect **`Lokeswarpj/Business-Twin-AI`**.
3. Render automatically reads [render.yaml](../render.yaml), builds the Docker image, checks `/api/health`, and gives you `https://paytm-business-twin-ai.onrender.com`.

> *Note on Render free tier:* Containers spin down after 15 minutes of inactivity (~30–50s cold wake-up on the first visit), and SQLite state resets on redeploy/restart (which is fine for synthetic demo sessions).

---

## Local Docker Test (Optional)

```bash
docker build -t business-twin-ai .
docker run -p 7860:7860 -e COOKIE_SECURE=true -e APP_ENV=production business-twin-ai
```
Then check `http://127.0.0.1:7860/api/health`.
