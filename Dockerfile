# Базовый Python образ
FROM python:3.13-slim

# Установка зависимостей системы
RUN apt-get update && apt-get install -y \
    openssh-client \
    libpq-dev \
    build-essential \
 && apt-get clean \
 && rm -rf /var/lib/apt/lists/*

# Установка рабочей директории
WORKDIR /bot

# Копируем requirements.txt заранее (для кэширования зависимостей)
COPY requirements.txt .

# Устанавливаем зависимости Python
RUN pip install -r requirements.txt

# Копируем проект

COPY . .

#перекидываем трафик с 8000 порта машины на 8000 порт контейнера
EXPOSE 8000

# Запуск main.py из папки app
CMD ["python", "bot/main.py"]