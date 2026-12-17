# ============================================================================
# Multi-stage Dockerfile for the Regulatory Change Impact Agent
# ============================================================================

# --- Stage 1: Python dependencies ---
FROM python:3.13-slim AS python-deps

WORKDIR /build

COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

# --- Stage 2: MCP server build ---
FROM node:22-slim AS mcp-build

WORKDIR /mcp

COPY mcp-server/package.json mcp-server/tsconfig.json ./
RUN npm ci --ignore-scripts

COPY mcp-server/src ./src
RUN npx tsc

# --- Stage 3: Final runtime image ---
FROM python:3.13-slim AS runtime

# Security: run as non-root
RUN groupadd -r appuser && useradd -r -g appuser -d /app -s /sbin/nologin appuser

WORKDIR /app

# Copy Python dependencies
COPY --from=python-deps /install /usr/local

# Copy application source
COPY main.py config.py ./
COPY agent/ ./agent/
COPY auth/ ./auth/
COPY integrations/ ./integrations/
COPY models/ ./models/

# Set ownership
RUN chown -R appuser:appuser /app

USER appuser

# Environment defaults
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    LOG_LEVEL=INFO \
    HOST=0.0.0.0 \
    PORT=8000

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')" || exit 1

ENTRYPOINT ["python", "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
