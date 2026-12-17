FROM python:3.13-slim AS base

LABEL maintainer="tax-compliance-team"
LABEL description="Tax Compliance & Filing Agent API"

# System dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# Non-root user
RUN groupadd -r taxagent && useradd -r -g taxagent -d /app -s /sbin/nologin taxagent
RUN chown -R taxagent:taxagent /app
USER taxagent

# Health check
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

EXPOSE 8000

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "4"]
