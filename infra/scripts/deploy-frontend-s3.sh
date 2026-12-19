#!/usr/bin/env bash
# Build the React/Vite frontend and deploy static assets to an Amazon S3 bucket
# (optionally invalidating a CloudFront distribution).
set -euo pipefail

if [[ -z "${FRONTEND_BUCKET:-}" || -z "${VITE_API_BASE_URL:-}" ]]; then
  echo "Usage: FRONTEND_BUCKET=my-bucket VITE_API_BASE_URL=https://api.example.com [CLOUDFRONT_DISTRIBUTION_ID=...] $0" >&2
  exit 1
fi

pnpm install --frozen-lockfile
VITE_API_BASE_URL="$VITE_API_BASE_URL" pnpm build

aws s3 sync dist/ "s3://${FRONTEND_BUCKET}/" --delete

if [[ -n "${CLOUDFRONT_DISTRIBUTION_ID:-}" ]]; then
  aws cloudfront create-invalidation \
    --distribution-id "$CLOUDFRONT_DISTRIBUTION_ID" \
    --paths "/*"
fi

echo "Frontend deployed to s3://${FRONTEND_BUCKET}/ (API: ${VITE_API_BASE_URL})"
