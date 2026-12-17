# ── Stage 1: Build MCP server ────────────────────────────────────────
FROM node:22-slim AS mcp-build

WORKDIR /app/mcp-server
COPY mcp-server/package.json mcp-server/tsconfig.json ./
RUN npm ci
COPY mcp-server/src/ src/
RUN npm run build

# ── Stage 2: Python API ─────────────────────────────────────────────
FROM python:3.13-slim AS api

# System deps for numpy/scipy
RUN apt-get update && \
    apt-get install -y --no-install-recommends gcc g++ && \
    rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install Python dependencies first (layer cache)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY config.py main.py ./
COPY agent/ agent/
COPY integrations/ integrations/
COPY simulation/ simulation/
COPY events/ events/
COPY models/ models/

# Copy built MCP server
COPY --from=mcp-build /app/mcp-server/dist /app/mcp-server/dist
COPY --from=mcp-build /app/mcp-server/node_modules /app/mcp-server/node_modules
COPY --from=mcp-build /app/mcp-server/package.json /app/mcp-server/package.json

# Non-root user
RUN useradd --create-home appuser
USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')"

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "4"]
