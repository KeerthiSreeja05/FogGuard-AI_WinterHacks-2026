#!/usr/bin/env bash
# End-to-end smoke test for FogGuard AI (works against localhost or deployed AWS URL).
# Usage: ./infra/scripts/smoke-test.sh http://localhost:8000
set -euo pipefail

BASE_URL="${1:-http://localhost:8000}"
BASE_URL="${BASE_URL%/}"

echo "==> 1. Checking /api/health at ${BASE_URL}"
curl -fsS "${BASE_URL}/api/health" | python3 -m json.tool

echo "==> 2. Checking /api/hazards"
HAZARD_COUNT="$(curl -fsS "${BASE_URL}/api/hazards" | python3 -c 'import sys, json; print(len(json.load(sys.stdin)))')"
echo "Hazards count: ${HAZARD_COUNT}"

echo "==> 3. Checking /api/vehicles"
VEHICLE_COUNT="$(curl -fsS "${BASE_URL}/api/vehicles" | python3 -c 'import sys, json; print(len(json.load(sys.stdin)))')"
echo "Vehicles count: ${VEHICLE_COUNT}"

echo "==> 4. Checking /api/visibility"
curl -fsS "${BASE_URL}/api/visibility" | python3 -c 'import sys, json; d=json.load(sys.stdin); print("fog_density:", d["fog_density"], "road_risk:", d["road_risk"])'

echo "==> 5. Checking /api/detection/status"
curl -fsS "${BASE_URL}/api/detection/status" | python3 -c 'import sys, json; d=json.load(sys.stdin); print("model:", d["model_name"], "device:", d["device"], "ready:", d["ready"])'

echo "==> 6. Checking /api/trust-network"
curl -fsS "${BASE_URL}/api/trust-network" | python3 -c 'import sys, json; d=json.load(sys.stdin); print("featured:", d["featured_hazard_id"], "score:", d["evaluation"]["score"], "status:", d["evaluation"]["status"])'

echo "==> 7. Checking /api/alerts"
ALERT_COUNT="$(curl -fsS "${BASE_URL}/api/alerts" | python3 -c 'import sys, json; print(len(json.load(sys.stdin)))')"
echo "Alerts count: ${ALERT_COUNT}"

echo "==> Smoke test PASSED against ${BASE_URL}"
