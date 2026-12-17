FROM python:3.12-slim

WORKDIR /app

# Install backend dependencies for shared services
COPY backend/requirements.txt backend-requirements.txt
RUN pip install --no-cache-dir -r backend-requirements.txt

COPY mcp_server/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/ backend/
COPY mcp_server/ .

EXPOSE 8001

CMD ["python", "server.py"]
