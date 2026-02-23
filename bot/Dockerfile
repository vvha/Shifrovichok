FROM python:3.13-slim

RUN apt-get update && apt-get install -y \
    openssh-client \
 && apt-get clean \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

COPY bot/ ./bot/

ENV PYTHONPATH="/app"

CMD ["python", "-m", "bot.main"]
