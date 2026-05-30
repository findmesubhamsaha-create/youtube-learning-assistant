FROM python:3.12-slim

WORKDIR /app

COPY pyproject.toml ./
COPY app/ ./app/

RUN pip install --upgrade pip \
 && pip install --no-cache-dir .

# Create appuser and a persistent data directory owned by that user.
# /tmp is the default DATABASE_PATH and is always writable, but data is lost
# on container restart.  Mount a volume at /app/data and set
# DATABASE_PATH=/app/data/learning_packages.db for persistence.
RUN adduser --disabled-password --gecos "" appuser \
 && mkdir -p /app/data \
 && chown appuser:appuser /app/data
USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/api/v1/health')"

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "2"]
