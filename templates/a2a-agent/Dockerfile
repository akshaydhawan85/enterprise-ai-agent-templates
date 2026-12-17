FROM python:3.12-slim
WORKDIR /app
COPY agent.py tools.py tracing.py ./
EXPOSE 8080
USER nobody
CMD ["python", "agent.py"]
