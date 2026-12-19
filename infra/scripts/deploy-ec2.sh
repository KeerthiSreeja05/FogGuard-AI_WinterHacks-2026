#!/usr/bin/env bash
# Deploy FogGuard AI backend + reverse-proxied frontend on an EC2 instance.
# Prerequisites on EC2: Docker + docker compose plugin, /opt/fogguard.env (created by CloudFormation).
set -euo pipefail

APP_DIR="${APP_DIR:-/opt/fogguard-ai}"
ENV_FILE="${ENV_FILE:-/opt/fogguard.env}"

if [[ ! -f "$ENV_FILE" ]]; then
  echo "ERROR: Missing $ENV_FILE. Copy backend/.env.example and populate AWS/RDS values." >&2
  exit 1
fi

cd "$APP_DIR"
git pull --ff-only

docker compose --env-file "$ENV_FILE" up -d --build backend frontend

echo "Waiting for backend health check..."
for i in {1..15}; do
  if curl -fsS http://127.0.0.1:8000/api/health >/dev/null 2>&1; then
    echo "FogGuard AI backend is healthy:"
    curl -s http://127.0.0.1:8000/api/health
    echo ""
    exit 0
  fi
  sleep 2
done

echo "WARNING: Backend did not become healthy in time. Check logs:"
docker compose logs --tail=50 backend
exit 1
