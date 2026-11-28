# ==============================================================================
# TeleGuard Enterprise - Backend Production Dockerfile
# Python 3.12 Slim with FastAPI, Uvicorn, and Pre-Trained XGBoost Pipeline
# ==============================================================================

FROM python:3.12-slim

# Install system dependencies
# - curl: Required for container healthcheck execution
# - libgomp1: Required for XGBoost OpenMP multi-threaded parallel inference
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/*

# Create dedicated unprivileged non-root application user
RUN useradd -m -u 10001 -s /bin/bash teleguard

# Configure working directory and Python runtime environment
WORKDIR /app
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONPATH=/app/backend \
    PORT=8000 \
    HOST=0.0.0.0 \
    DATASET_PATH=/app/data/TelcoCustomerChurn.csv

# Install Python dependencies first (leverages Docker layer cache)
COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --no-cache-dir -r /app/backend/requirements.txt

# Copy backend application source code and pre-trained ML artifacts
COPY --chown=teleguard:teleguard backend/app /app/backend/app
COPY --chown=teleguard:teleguard backend/artifacts /app/backend/artifacts

# Copy raw dataset to clean, predictable path (/app/data/TelcoCustomerChurn.csv)
# Runtime requirement: DashboardAnalyticsService requires raw_df for customer detail profile lookups
COPY --chown=teleguard:teleguard TelcoCustomerChurn.csv /app/data/TelcoCustomerChurn.csv

# Switch execution to dedicated unprivileged user
USER teleguard
WORKDIR /app/backend

# Expose internal FastAPI application port
EXPOSE 8000

# Docker healthcheck querying existing /health endpoint
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD curl -f http://127.0.0.1:8000/health || exit 1

# ==============================================================================
# CRITICAL WORKER & PROXY ARCHITECTURE NOTE:
# 1. Workers is explicitly set to 1 because the current authentication rate limiter
#    (LoginRateLimiter) and JWT token revocation blocklist (_REVOKED_JTIS) operate
#    in-memory using process-local state. Running multiple Uvicorn workers will fragment
#    state across isolated worker processes, allowing rate-limit bypassing and failing
#    cross-worker token revocation. When distributed Redis caching is integrated in
#    Step 9D, workers can be safely increased to multiple workers (e.g., WEB_CONCURRENCY=4).
# 2. --proxy-headers and --forwarded-allow-ips=172.20.0.0/24,127.0.0.1 enforce least-privilege
#    trust, allowing forwarded IP headers ONLY from the dedicated internal Nginx proxy
#    and localhost, rejecting arbitrary external client-supplied forwarded headers.
# ==============================================================================
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--proxy-headers", "--forwarded-allow-ips=172.20.0.0/24,127.0.0.1"]
