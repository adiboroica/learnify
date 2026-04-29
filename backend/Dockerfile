FROM python:3.12-slim AS base

WORKDIR /app

RUN apt-get update && apt-get install -y curl && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml .
COPY src/ src/

RUN pip install . --no-cache-dir

ENV PYTHONPATH=/app/src

# --- Dev/test target ---
FROM base AS dev

COPY tests/ tests/
RUN pip install ".[dev]" --no-cache-dir

# --- Production target ---
FROM base AS prod

EXPOSE 8000

CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
