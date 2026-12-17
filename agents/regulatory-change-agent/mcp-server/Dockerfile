FROM node:22-slim AS build

WORKDIR /app

COPY package.json ./
RUN npm ci --ignore-scripts

COPY tsconfig.json ./
COPY src/ ./src/
RUN npx tsc

# --- Runtime ---
FROM node:22-slim

RUN groupadd -r appuser && useradd -r -g appuser -d /app -s /sbin/nologin appuser

WORKDIR /app

COPY package.json ./
RUN npm ci --omit=dev --ignore-scripts

COPY --from=build /app/dist ./dist

RUN chown -R appuser:appuser /app
USER appuser

ENV NODE_ENV=production \
    MCP_PORT=3001

EXPOSE 3001

CMD ["node", "dist/server.js"]
