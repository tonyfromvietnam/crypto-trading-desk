FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
ENV PYTHONPATH=/app
ENV PAPER_TRADING=true
CMD ["python", "-m", "apps.ingest.main", "--once"]
