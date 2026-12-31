# syntax=docker/dockerfile:1

FROM node:24-bookworm-slim AS front
WORKDIR /front
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim-bookworm
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        ca-certificates \
        ffmpeg \
        libchromaprint1 \
        libwebp7 \
        mediainfo \
        tini \
        tzdata \
        util-linux \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --uid 10001 --shell /usr/sbin/nologin app

WORKDIR /app
COPY pyproject.toml README.md ./
COPY backend ./backend
RUN pip install --no-cache-dir . \
    && rm -rf /root/.cache

COPY --from=front /front/dist /app/frontend

ENV VIDEO_DOUBLONS_RACINES=/videos \
    VIDEO_DOUBLONS_CACHE=/cache \
    VIDEO_DOUBLONS_FRONT=/app/frontend \
    VIDEO_DOUBLONS_HOTE=0.0.0.0 \
    VIDEO_DOUBLONS_PORT=8080 \
    TZ=Africa/Porto-Novo \
    PYTHONUNBUFFERED=1

COPY docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh
RUN chmod +x /usr/local/bin/docker-entrypoint.sh \
    && mkdir -p /videos /cache && chown -R app:app /cache /app
EXPOSE 8080
HEALTHCHECK --interval=15s --timeout=5s --start-period=20s --retries=5 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/api/sante')"
ENTRYPOINT ["tini", "--", "/usr/local/bin/docker-entrypoint.sh"]
CMD ["python", "-m", "video_doublons_api"]
