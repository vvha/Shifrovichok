FROM node:22-slim AS frontend
WORKDIR /src
COPY web/frontend/package*.json ./
RUN npm ci
COPY web/frontend/ ./
RUN npm run build

FROM python:3.14-slim
WORKDIR /app
COPY web/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY web/*.py ./web/
COPY --from=frontend /src/dist ./web/frontend/dist
EXPOSE 8080
ENV PYTHONPATH=/app
CMD ["uvicorn", "web.app:app", "--host", "0.0.0.0", "--port", "8080"]
