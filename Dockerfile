FROM python:3.12-slim

WORKDIR /app

# Base utilities needed before Playwright installs its own deps
RUN apt-get update && apt-get install -y \
    wget curl gnupg ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies (separate layer for caching)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Install Chromium + all its system dependencies via Playwright's official method
RUN playwright install-deps chromium && playwright install chromium

# Copy application code only (frontend/venv excluded via .dockerignore)
COPY backend/ ./backend/
COPY orchestrator/ ./orchestrator/
COPY run.py .

EXPOSE 8080

# Cloud Run sets $PORT; uvicorn reads it at startup
CMD ["sh", "-c", "uvicorn backend.api:app --host 0.0.0.0 --port ${PORT:-8080}"]
