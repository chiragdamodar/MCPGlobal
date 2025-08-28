ready-to-use Dockerfiles for your API (FastAPI) and frontend (Next.js). They work with the
docker-compose.dev.yml you already have and are optimized for fast local development
(volume mounting + hot reload). I also added a short /production note and a
.dockerignore suggestion.
1) Dockerfile.api (FastAPI —
dev-friendly)
Save as Dockerfile.api at repo root.
# Dockerfile.api
FROM python:3.11-slim
# --- system deps
RUN apt-get update && apt-get install -y --no-install-recommends \
build-essential gcc libpq-dev curl ca-certificates \
&& rm -rf /var/lib/apt/lists/*
# --- non-root user
RUN useradd --create-home --shell /bin/bash appuser
WORKDIR /app
# --- copy dependency files first (cache)
COPY pyproject.toml poetry.lock* /app/ 2>/dev/null || true
COPY requirements.txt /app/ 2>/dev/null || true
# --- install dependencies
# If you use poetry/pipenv, replace below with your tool commands.
RUN pip install --upgrade pip setuptools wheel
RUN if [ -f requirements.txt ]; then pip install -r requirements.txt; fi
# --- copy app
COPY . /app
RUN chown -R appuser:appuser /app
USER appuser
ENV PYTHONUNBUFFERED=1
ENV PORT=8000
EXPOSE 8000
# dev default: use reload. For production override CMD to a production server line.
CMD ["uvicorn"
,
"api.main:app"
"
--host"
"0.0.0.0"
"
,
,
,
--port"
"8000"
"
,
,
--reload"]
Notes:
●
●
●
This expects either requirements.txt (preferred for simplicity) or you can adapt to
Poetry by replacing the install lines.
Keeps --reload for fast dev feedback. For production use --workers or a production
ASGI server (gunicorn + uvicorn workers).
If you need psycopg2, ensure libpq-dev is available (included).
2) Dockerfile.frontend (Next.js — dev
+ optional production multi-stage)
Save as Dockerfile.frontend inside ./frontend (or adjust context in compose).
# Dockerfile.frontend
# Stage 1: deps + dev
FROM node:18-alpine AS base
WORKDIR /app
# install pnpm for faster installs (optional)
RUN corepack enable && corepack prepare pnpm@latest --activate
COPY package.json pnpm-lock.yaml*
./
RUN pnpm install --frozen-lockfile --unsafe-perm
# Copy sources
COPY . .
# default: development server (hot reload)
ENV PORT=3000
EXPOSE 3000
CMD ["pnpm"
,
"dev"]
# --- Optional production stage (build + start)
# To use production image, uncomment and build target=production
FROM base AS production
RUN pnpm build
ENV NODE
_
ENV=production
CMD ["pnpm"
,
"start"]
Notes:
●
Compose dev setup should mount ./frontend:/app so edits reflect instantly.
●
pnpm is used here (consistent with your repo). If you use npm or yarn, swap the
commands.
●
For production, build with docker build --target production or use a separate
Dockerfile.
3) .dockerignore (suggested)
Place at repo root (and in frontend/).
node
modules
_
__pycache
__
*
.pyc
.env
.env.local
.vscode
.DS
Store
_
dist
build
.secrets
secrets/
seeds/seed
_
data.json
Remove seeds/seed_data.json from image if you prefer not to copy seed files into the
container.
4) Quick dev tips / how to use with your
compose
The docker-compose.dev.yml you have already references these Dockerfiles. Run:
cp .env.example .env # fill test values
docker-compose -f docker-compose.dev.yml up --build -d
●
To seed Postgres from host (recommended): install psycopg2 locally or exec into api
container:
docker-compose exec api python scripts/seed.py --file seeds/seed
_
data.json
●
To run frontend in prod image (if using multi-stage build):
docker build -f frontend/Dockerfile.frontend --target production -t truetable-frontend:prod
frontend
docker run -p 3000:3000 truetable-frontend:prod
●
5) Production notes (short)
For production, drop --reload and use uvicorn with multiple workers behind a process
manager (or use gunicorn -k uvicorn.workers.UvicornWorker). Example:
CMD ["gunicorn"
"
-k"
"uvicorn.workers.UvicornWorker"
,
,
,
"api.main:app"
"
-w"
"4"
"
-b"
,
,
,
,
"0.0.0.0:8000"
"
,
--log-level"
,
"info"]
●
●
Serve Next.js in production with a multi-stage build and set NODE_ENV=production.
Use an HTTP reverse proxy (Traefik/Nginx) and enable HTTPS in front.