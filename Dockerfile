# Stage 1: Build React + Vite Frontend
FROM node:22-alpine AS frontend-build
WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# Stage 2: Production FastAPI + SQLite FTS5 Server
FROM python:3.12-slim
WORKDIR /app/backend

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    FRONTEND_DIST_DIR=/app/frontend/dist \
    BOOKS_DB_PATH=/data/books_index.db \
    CRAWL_RATE_LIMIT_PER_MIN=6 \
    PORT=8000

COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# Copy backend source and pre-seeded 1,068-book starter database
COPY backend/*.py ./
COPY backend/books_index.db ./books_index.db

# Copy compiled React SPA assets from Stage 1
COPY --from=frontend-build /app/frontend/dist /app/frontend/dist

# Ensure persistent volume mount directory exists
RUN mkdir -p /data

EXPOSE 8000

CMD ["sh", "-c", "uvicorn main:app --host 0.0.0.0 --port ${PORT:-8000}"]
