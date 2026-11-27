FROM python:3.13-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PROVERYATOR_HOST=0.0.0.0 \
    PROVERYATOR_PORT=8000 \
    PROVERYATOR_RELOAD=0 \
    PROVERYATOR_DB=/app/data/proveryator.db \
    PROVERYATOR_WORDS=/app/words.txt

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app
COPY templates ./templates
COPY static ./static
COPY words.txt run.py ./

RUN mkdir -p /app/data

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health')"

CMD ["python", "run.py"]
