FROM python:3.11-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=1024 \
    DATA_DIR=/app/data

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

RUN mkdir -p /app/data /app/static/uploads \
    && python seed_demo.py

EXPOSE 1024

CMD ["sh", "-c", "gunicorn --bind 0.0.0.0:${PORT:-1024} --workers 1 --threads 4 --timeout 120 app:app"]
