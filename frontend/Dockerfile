# Imagen de producción del frontend (Next.js "standalone"). Se construye desde docker-compose.yml.
# 1) Dependencias
FROM node:22-alpine AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci

# 2) Build
FROM node:22-alpine AS build
WORKDIR /app
COPY --from=deps /app/node_modules ./node_modules
COPY . .
# Vacía = la API se llama en el mismo dominio (/api/v1/...), que Caddy envía al backend.
# Las variables NEXT_PUBLIC_ se fijan en el build, no al arrancar el contenedor.
ARG NEXT_PUBLIC_API_URL=""
ENV NEXT_PUBLIC_API_URL=$NEXT_PUBLIC_API_URL \
    NEXT_TELEMETRY_DISABLED=1
RUN npm run build

# 3) Ejecución: solo los archivos que Next necesita
FROM node:22-alpine AS runner
WORKDIR /app
ENV NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1 \
    PORT=3000 \
    HOSTNAME=0.0.0.0
RUN addgroup -S tenis && adduser -S tenis -G tenis
COPY --from=build --chown=tenis:tenis /app/.next/standalone ./
COPY --from=build --chown=tenis:tenis /app/.next/static ./.next/static
COPY --from=build --chown=tenis:tenis /app/public ./public
USER tenis
EXPOSE 3000
CMD ["node", "server.js"]
