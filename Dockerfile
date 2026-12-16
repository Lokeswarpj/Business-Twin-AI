# Multi-stage single-origin build for Paytm Business Twin AI (Team Melonwave)
# Stage 1: Build React + TypeScript frontend
FROM node:22-alpine AS frontend-builder
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# Stage 2: FastAPI + scikit-learn runtime serving /api/* and frontend/dist
FROM python:3.12-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    APP_ENV=production \
    APP_HOST=0.0.0.0 \
    COOKIE_SECURE=true \
    COOKIE_SAMESITE=lax \
    ALLOW_HOSTED_DEMO_RESET=true \
    FRONTEND_DIST_DIR=/app/frontend/dist

WORKDIR /app/backend

RUN useradd -m -u 1000 appuser

COPY backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY --chown=appuser:appuser backend/ ./
COPY --from=frontend-builder --chown=appuser:appuser /app/frontend/dist /app/frontend/dist

RUN mkdir -p /app/backend/data/generated /app/backend/data/uploads /app/backend/artifacts/models /app/backend/artifacts/metrics /home/appuser/.business-twin-ai \
    && chown -R appuser:appuser /app/backend /home/appuser/.business-twin-ai

USER appuser

# Pre-build synthetic SQLite state (60 merchants) and trained ML artifact (hgb-demand-v1.0)
RUN python -m app.migrate \
    && python -m app.data.seed --reset \
    && python -m app.ml.train

EXPOSE 7860

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import os, urllib.request; port = os.environ.get('PORT', '7860'); urllib.request.urlopen(f'http://127.0.0.1:{port}/api/health', timeout=4)"

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-7860}"]
