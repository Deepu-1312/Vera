# Vera Bot — works on Railway, HuggingFace Spaces, Render, Fly.io
FROM python:3.11-slim

WORKDIR /app

# Install dependencies first for better layer caching
COPY requirements.txt /app/
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Copy the app package
COPY app/ /app/app/

# Default to 7860 (HF Spaces convention) if $PORT not set
ENV PORT=7860
EXPOSE 7860

# HF Spaces sets up a non-root user; make sure we can write logs etc
RUN mkdir -p /app/logs && chmod -R 777 /app

# Single worker keeps the in-memory context store consistent
CMD uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-7860} --workers 1
