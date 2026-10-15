FROM python:3.14-slim

WORKDIR /app

COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

COPY platega-sdk-python/ ./platega-sdk-python/

RUN pip install --no-cache-dir ./platega-sdk-python/

COPY payment/ ./payment/

ENV PYTHONPATH="/app"

EXPOSE 5436

CMD ["uvicorn", "payment.app:app", "--host", "0.0.0.0", "--port", "5436"]
