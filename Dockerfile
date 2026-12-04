FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
ENV PYTHONPATH=/app
# Print logs immediately, so `docker compose logs` shows them.
ENV PYTHONUNBUFFERED=1
ENV PAPER_TRADING=true
CMD ["python", "-m", "apps.ingest.main", "--once"]
