FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy backend services for direct imports
COPY ../backend/app /app/app
COPY . /app/mcp_server

WORKDIR /app/mcp_server

CMD ["python", "server.py"]
