# syntax=docker/dockerfile:1

###############################################################################
# deps — install Python dependencies into an isolated virtualenv
###############################################################################
FROM python:3.11-slim AS deps
ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /app
COPY requirements.txt .
RUN python -m venv /opt/venv && \
    /opt/venv/bin/pip install --upgrade pip && \
    /opt/venv/bin/pip install -r requirements.txt

###############################################################################
# test — run the suite in the image (no DB needed; tests use throwaway SQLite)
# Build with:  docker build --target test .
###############################################################################
FROM deps AS test
COPY . .
RUN /opt/venv/bin/pytest

###############################################################################
# runtime — minimal, non-root production image
###############################################################################
FROM python:3.11-slim AS runtime
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PATH="/opt/venv/bin:$PATH"
WORKDIR /app

# Run as an unprivileged user.
RUN addgroup --system app && adduser --system --ingroup app app

COPY --from=deps /opt/venv /opt/venv
COPY app ./app
COPY docs ./docs

USER app
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3)" || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
