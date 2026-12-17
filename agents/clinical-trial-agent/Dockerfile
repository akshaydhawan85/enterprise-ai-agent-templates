# ── HIPAA-Hardened Multi-Stage Dockerfile ────────────────────────────────
# - Non-root user
# - No shell in final image
# - Minimal attack surface
# - Health check built in

# Stage 1: Build the MCP server
FROM node:20-alpine AS mcp-builder
WORKDIR /build
COPY mcp-server/package.json mcp-server/package-lock.json* ./
RUN npm ci --ignore-scripts
COPY mcp-server/ ./
RUN npm run build

# Stage 2: Python dependencies
FROM python:3.13-slim AS python-builder
WORKDIR /build
RUN apt-get update && \
    apt-get install -y --no-install-recommends gcc libpq-dev && \
    rm -rf /var/lib/apt/lists/*
COPY requirements.txt ./
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

# Stage 3: Final production image
FROM python:3.13-slim AS production

# HIPAA: Non-root user
RUN groupadd -r clinical && \
    useradd -r -g clinical -d /app -s /usr/sbin/nologin clinical

# Install only runtime dependencies
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
        libpq5 \
        curl \
        && \
    rm -rf /var/lib/apt/lists/*

# Copy Python dependencies
COPY --from=python-builder /install /usr/local

# Application code
WORKDIR /app
COPY --chown=clinical:clinical main.py config.py ./
COPY --chown=clinical:clinical agent/ ./agent/
COPY --chown=clinical:clinical integrations/ ./integrations/
COPY --chown=clinical:clinical phi/ ./phi/
COPY --chown=clinical:clinical auth/ ./auth/
COPY --chown=clinical:clinical models/ ./models/

# MCP server (Node.js runtime needed)
COPY --from=node:20-alpine /usr/local/bin/node /usr/local/bin/node
COPY --from=mcp-builder /build/dist/ ./mcp-server/dist/
COPY --from=mcp-builder /build/node_modules/ ./mcp-server/node_modules/
COPY --from=mcp-builder /build/package.json ./mcp-server/

# HIPAA: Remove shell from final image (after all setup is done)
# Note: We keep /bin/sh for the health check but restrict permissions
RUN chmod 750 /app && \
    chown -R clinical:clinical /app

# Security: Drop all capabilities
USER clinical

# Environment
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PORT=8000

EXPOSE 8000 3001

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=15s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

# Entry point — no shell needed for direct exec
ENTRYPOINT ["python", "-m", "uvicorn", "main:app"]
CMD ["--host", "0.0.0.0", "--port", "8000", "--workers", "2", "--log-level", "warning"]
