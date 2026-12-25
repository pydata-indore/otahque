# syntax=docker/dockerfile:1
# Otahque's image (Chapter 63). Base images are pinned by digest;
# a monthly rebuild moves the pins. The Zerops demo does not use
# this file (deploy/zerops/README.md).

FROM node:26.13.0-slim@sha256:5adad64f9a1fca2d51972caa65983634c8a774eb300d72b20f7f2a0f60368072 AS assets
WORKDIR /build
COPY package.json package-lock.json ./
RUN npm ci --ignore-scripts
COPY . .
RUN npm run build

FROM python:3.14.9-slim-bookworm@sha256:945c2676dc2b18e0c1f16879244122c57c0ffede60006bf3df159c507a31bcae AS app
# Chapter 64: the release name, so a rollback can be checked.
ARG RELEASE=local
LABEL org.opencontainers.image.version=$RELEASE
COPY --from=ghcr.io/astral-sh/uv:0.13.5@sha256:32a7bb39b496babbd997b0a39a4d66c126bdaf5661b302bf6f06abda8deca6ff /uv /uvx /bin/
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    PATH=/opt/venv/bin:$PATH
RUN groupadd --system --gid 10001 otahque \
 && useradd --system --uid 10001 --gid otahque \
      --home-dir /app --shell /usr/sbin/nologin otahque
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-dev --no-install-project
COPY . .
COPY --from=assets /build/static/otahque/site.css \
     static/otahque/site.css
COPY --from=assets /build/static/otahque/build \
     static/otahque/build
# Collect static files with throwaway values: no secret is baked
# into a layer, and the settings load without a real environment.
RUN DJANGO_SETTINGS_MODULE=config.settings.production \
    DJANGO_SECRET_KEY=build-only-not-a-secret \
    OTAHQUE_ENCRYPTION_KEYS=$(python -c "\
      from cryptography.fernet import Fernet; \
      print(Fernet.generate_key().decode())") \
    DJANGO_ALLOWED_HOSTS=build.invalid \
    DJANGO_HTTPS=False \
    DB_ENGINE=django.db.backends.postgresql DB_NAME=build \
    DB_USER=build DB_PASSWORD=build \
    DJANGO_EMAIL_HOST=build.invalid \
    python manage.py collectstatic --noinput
# Uploads go to media/ (Chapter 42); the application user
# owns it, so a new named volume starts writable.
RUN mkdir -p media \
 && chown otahque:otahque media
USER otahque
EXPOSE 8000
CMD ["daphne", "-b", "0.0.0.0", "-p", "8000", \
     "config.asgi:application"]

# The test stage adds the dev group (test helpers and Playwright)
# and a Chromium for the browser tests. The app stage stays small.
FROM app AS test
USER root
RUN apt-get update \
 && apt-get install -y --no-install-recommends libatomic1 \
 && rm -rf /var/lib/apt/lists/*
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --group dev --no-install-project
# A shared path, so the non-root user finds the browser (root's
# cache is under /root, which otahque cannot read).
ENV PLAYWRIGHT_BROWSERS_PATH=/opt/ms-playwright
RUN playwright install --with-deps chromium \
 && rm -rf /var/lib/apt/lists/*
# The accessibility tests load axe-core from node_modules; the
# .dockerignore keeps node_modules out, so copy only that package
# from the assets stage. Tracing writes to traces/.
COPY --from=assets /build/node_modules/axe-core /app/node_modules/axe-core
RUN mkdir -p traces && chown otahque:otahque traces
USER otahque

FROM caddy:2@sha256:ba5419d52b77fc3e52d78418342ed27f009d9d36dbae790d12a5dfbbde1b4ab7 AS proxy
COPY deploy/Caddyfile /etc/caddy/Caddyfile
