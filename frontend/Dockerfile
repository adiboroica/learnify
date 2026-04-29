FROM node:22-slim AS base

WORKDIR /app

# Install dependencies — `npm ci` requires package-lock.json and is reproducible.
COPY package.json package-lock.json ./
RUN npm ci

# Copy source
COPY . .

# `NEXT_PUBLIC_*` env vars are inlined at build time, not runtime — Docker
# Compose's `environment:` setting wouldn't reach the browser bundle. The build
# arg here lets compose pass an API URL into the build (audit M4).
ARG NEXT_PUBLIC_API_URL=http://localhost:8080
ENV NEXT_PUBLIC_API_URL=$NEXT_PUBLIC_API_URL

# Build
RUN npm run build

# Production
FROM node:22-slim AS runner
WORKDIR /app

ENV NODE_ENV=production

COPY --from=base /app/.next/standalone ./
COPY --from=base /app/.next/static ./.next/static

EXPOSE 3000

CMD ["node", "server.js"]
