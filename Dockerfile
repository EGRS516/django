FROM python:3.12-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

RUN apt-get update && apt-get install -y \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

RUN adduser --disabled-password --no-create-home django-user

COPY . .
RUN chmod +x entrypoint.sh && chown -R django-user:django-user /app

USER django-user

EXPOSE 8000

ENTRYPOINT ["./entrypoint.sh"]
