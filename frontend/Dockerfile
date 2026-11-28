# ==============================================================================
# TeleGuard Enterprise - Frontend Multi-Stage Dockerfile
# Stage 1: Build static assets using Node.js 22 Active LTS (Alpine)
# Stage 2: Serve compiled React SPA using Nginx 1.26 Stable Alpine
# ==============================================================================

# ------------------------------------------------------------------------------
# Stage 1: Frontend Build Environment
# Node.js 22 (Jod) is the official Active LTS release (supported through April 2027).
# Alpine image minimizes builder footprint while npm ci respects package-lock.json v3.
# ------------------------------------------------------------------------------
FROM node:22-alpine AS builder

WORKDIR /app

# Copy dependency manifests and install exact dependencies via lockfile
COPY package.json package-lock.json ./
RUN npm ci

# Copy application source code and configuration files
COPY index.html ./
COPY tsconfig*.json ./
COPY vite.config.ts ./
COPY tailwind.config.js ./
COPY postcss.config.js ./
COPY public/ ./public/
COPY src/ ./src/

# Compile TypeScript and build production bundle
RUN npm run build

# ------------------------------------------------------------------------------
# Stage 2: Production Nginx Runtime
# Nginx 1.26 Alpine is the official NGINX Stable release branch (even minor version)
# providing long-term security maintenance and critical bug fixes.
# ------------------------------------------------------------------------------
FROM nginx:1.26-alpine AS runtime

# Remove default boilerplate files
RUN rm -rf /usr/share/nginx/html/*

# Copy compiled SPA bundle from builder stage
COPY --from=builder /app/dist /usr/share/nginx/html

# Copy optimized frontend Nginx configuration
COPY nginx.conf /etc/nginx/conf.d/default.conf

# Expose internal frontend container port
EXPOSE 80

# Internal health check validating Nginx responds
HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
    CMD wget -q --spider http://127.0.0.1:80/healthz || exit 1

# Start Nginx in foreground
CMD ["nginx", "-g", "daemon off;"]
