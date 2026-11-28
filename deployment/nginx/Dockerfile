# ==============================================================================
# TeleGuard Enterprise - Dedicated Nginx Reverse Proxy Dockerfile
# Nginx 1.26 Alpine: Official Stable branch with long-term maintenance
# ==============================================================================

FROM nginx:1.26-alpine

# Remove default boilerplate configuration
RUN rm -f /etc/nginx/conf.d/default.conf

# Copy TeleGuard Enterprise reverse proxy configuration
COPY teleguard.conf /etc/nginx/conf.d/default.conf

# Expose HTTP (80) and optional HTTPS (443)
EXPOSE 80 443

# Healthcheck testing proxy health endpoint
HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
    CMD wget -q --spider http://127.0.0.1:80/proxy-health || exit 1

CMD ["nginx", "-g", "daemon off;"]
