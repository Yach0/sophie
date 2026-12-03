FROM docker.io/oven/bun:1.3.14 AS bun

FROM docker.io/library/node:24-bookworm-slim AS build
COPY --from=bun /usr/local/bin/bun /usr/local/bin/bun
WORKDIR /app
COPY package.json bun.lock ./
RUN bun install --frozen-lockfile
COPY . .
ARG VITE_TELEGRAM_BOT_NAME
RUN VITE_TELEGRAM_BOT_NAME="$VITE_TELEGRAM_BOT_NAME" bun run build

FROM bun AS runtime
WORKDIR /app
ENV NODE_ENV=production
COPY package.json bun.lock ./
RUN bun install --frozen-lockfile --production
COPY --from=build /app/dist ./dist
USER bun
EXPOSE 3000
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD ["bun", "-e", "if (!(await fetch('http://127.0.0.1:3000/login')).ok) process.exit(1)"]
CMD ["bun", "run", "start"]
