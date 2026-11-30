FROM node:22-bookworm-slim@sha256:c3de60bf2f9dd0ac6370e6117950ff62d6e339527e7472301c9c78a017978392 AS dashboard
WORKDIR /build/frontend
COPY frontend/package*.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/index.html frontend/vite.config.js ./
COPY frontend/src ./src
RUN npm run build

FROM python:3.12-slim-bookworm@sha256:7753c33391fc9f01d1984375bf375eb6686d52ba10db6043a86634a5ccf90dcf AS application
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
COPY backend/requirements.lock.txt backend/requirements.lock.txt
RUN pip install --disable-pip-version-check -r backend/requirements.lock.txt \
    && groupadd --gid 10001 moneyfriend \
    && useradd --uid 10001 --gid moneyfriend --no-create-home moneyfriend \
    && mkdir -p /app/data && chown 10001:10001 /app/data
COPY backend ./backend
COPY flows ./flows
COPY assets ./assets
COPY --from=dashboard /build/frontend/dist ./frontend/dist
RUN chmod -R a+rX /app/backend /app/flows /app/assets /app/frontend
USER 10001:10001
EXPOSE 8000
CMD ["uvicorn", "backend.app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--proxy-headers", "--forwarded-allow-ips", "*", "--no-access-log"]
