FROM python:3.14-slim

# Системные зависимости
RUN apt-get update && apt-get install -y \
    libpq-dev \
    build-essential \
    postgresql-client \
 && apt-get clean \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

COPY backend/ ./backend/

EXPOSE 5000

ENV PYTHONPATH="/app"

CMD ["uvicorn", "backend.app:app", "--host", "0.0.0.0", "--port", "5000"]
