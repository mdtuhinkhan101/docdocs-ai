# Frontend (Next.js 16) image. Three stages: install dependencies, build, run. The final image holds only the self-contained server
# that "next build" produces with NEXT_OUTPUT=standalone (no node_modules from the build stage, no source code, no dev dependencies).
#
# Build:  docker build -t docdocs-frontend ./frontend
# NOT VERIFIED by the author: the build environment could not pull base images (see docs/DEPLOYMENT.md).

FROM node:22-alpine AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci

FROM node:22-alpine AS build
WORKDIR /app
ENV NEXT_TELEMETRY_DISABLED=1 NEXT_OUTPUT=standalone
COPY --from=deps /app/node_modules ./node_modules
COPY . .
RUN npm run build

FROM node:22-alpine AS run
WORKDIR /app
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 PORT=3000 HOSTNAME=0.0.0.0
# API_KEY and BACKEND_URL are read at run time (never baked into the image): see docker-compose.yml
COPY --from=build --chown=node:node /app/.next/standalone ./
COPY --from=build --chown=node:node /app/.next/static ./.next/static
COPY --from=build --chown=node:node /app/public ./public
USER node
EXPOSE 3000
HEALTHCHECK --interval=15s --timeout=5s --start-period=20s --retries=5 \
  CMD node -e "fetch('http://127.0.0.1:3000/').then(r=>process.exit(r.ok?0:1)).catch(()=>process.exit(1))"
CMD ["node", "server.js"]
