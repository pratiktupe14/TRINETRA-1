FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    SAFE_MODE=true \
    CYBERHEAL_SAFE_MODE=true \
    TRINETRA_OFFLINE_ONLY=true \
    TRINETRA_HOST=0.0.0.0 \
    TRINETRA_PORT=8000

WORKDIR /app

COPY requirements.txt /app/
RUN pip install --no-cache-dir -r requirements.txt

COPY . /app

RUN useradd -m -u 10001 trinetra && chown -R trinetra:trinetra /app/artifacts
USER trinetra

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health')" || exit 1

CMD ["python", "run_backend.py"]
