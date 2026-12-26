FROM python:3.12-slim
WORKDIR /app
COPY server.py auth.py jobs.py signed_links.py widget.html ./
EXPOSE 8082
USER nobody
CMD ["python", "server.py"]
