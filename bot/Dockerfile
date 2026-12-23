FROM python:3.14-slim

RUN apt-get update && apt-get install -y \
    openssh-client \
 && apt-get clean \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

COPY bot/ ./bot/

ENV PYTHONPATH="/app"

EXPOSE 8000

CMD ["uvicorn", "bot.main:app", "--host", "0.0.0.0", "--port", "8000"]
