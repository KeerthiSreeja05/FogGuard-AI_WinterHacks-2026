# FogGuard AI — AWS Deployment & End-to-End Verification Guide

## Prerequisites

- AWS account with CLI configured (`aws configure`)
- Existing EC2 Key Pair in your target region (e.g., `us-east-1`)
- Docker (for local container verification) or an EC2 instance provisioned via CloudFormation
- `pnpm` + Node.js 22 (for building the frontend for S3/CloudFront if deploying separately)

## Option 1: Provision Infrastructure with CloudFormation

```bash
aws cloudformation deploy \
  --template-file infra/cloudformation/fogguard-stack.yaml \
  --stack-name fogguard-ai \
  --capabilities CAPABILITY_NAMED_IAM \
  --region us-east-1 \
  --parameter-overrides \
    KeyPairName=YOUR_KEY_PAIR \
    DbPassword=CHANGE_ME_STRONG_PASSWORD \
    AllowedSshCidr=YOUR_PUBLIC_IP/32 \
    RepoUrl=https://github.com/YOUR_ORG/FogGuard-AI_WinterHacks-2026.git
```

Inspect outputs:

```bash
aws cloudformation describe-stacks \
  --stack-name fogguard-ai \
  --query "Stacks[0].Outputs" \
  --output table
```

Key outputs: `MediaBucketName`, `RdsEndpoint`, `BackendPublicIp`, `BackendHealthUrl`, `WebSocketUrl`, `CloudWatchLogGroupName`.

## Option 2: Deploy Backend & Reverse-Proxied Frontend on EC2

SSH into the EC2 host (using the key pair from above):

```bash
ssh -i YOUR_KEY_PAIR.pem ec2-user@<BackendPublicIp>
```

Clone the repo and run the deploy script (CloudFormation already writes `/opt/fogguard.env` with RDS, S3, and CloudWatch configured):

```bash
sudo mkdir -p /opt/fogguard-ai && sudo chown ec2-user:ec2-user /opt/fogguard-ai
git clone https://github.com/YOUR_ORG/FogGuard-AI_WinterHacks-2026.git /opt/fogguard-ai
cd /opt/fogguard-ai
chmod +x infra/scripts/*.sh
./infra/scripts/deploy-ec2.sh
```

> **Note on `yolov8n.pt`:** In Git, `backend/yolov8n.pt` is tracked via Git LFS. The `backend/Dockerfile` automatically detects a small LFS pointer file and downloads the real YOLOv8n weights during image build.

> **Enabling AWS IoT Core (optional):**
> 1. Get your IoT endpoint: `aws iot describe-endpoint --endpoint-type iot:Data-ATS`
> 2. Set `AWS_IOT_ENABLED=true` and `AWS_IOT_ENDPOINT=<endpoint>` in `/opt/fogguard.env`
> 3. Re-run `./infra/scripts/deploy-ec2.sh`

## Option 3: Host Frontend Separately on S3 + CloudFront

```bash
FRONTEND_BUCKET=your-fogguard-frontend-bucket \
VITE_API_BASE_URL=https://api.your-domain.com \
CLOUDFRONT_DISTRIBUTION_ID=E1234567890ABC \
./infra/scripts/deploy-frontend-s3.sh
```

Update `CORS_ORIGINS` in `/opt/fogguard.env` to include your CloudFront or custom domain URL, then restart the backend container:

```bash
docker compose --env-file /opt/fogguard.env restart backend
```

## Enabling HTTPS & WSS (Production)

For secure `https://` API traffic and `wss://` WebSockets:

- **Recommended:** Place an AWS Application Load Balancer (ALB) with an ACM TLS certificate in front of EC2 (`8000` or `80`). ALB natively supports WebSocket upgrades over `wss://`.
- **Alternative:** Point your domain to the EC2 IP and add Certbot / Let's Encrypt TLS termination in Nginx.

Once HTTPS is enabled, set `VITE_API_BASE_URL=https://api.your-domain.com`; the frontend automatically connects to `wss://api.your-domain.com/ws/live`.

## End-to-End Verification Checklist

1. **Run the API smoke test script:**
   ```bash
   ./infra/scripts/smoke-test.sh http://<BackendPublicIp>:8000
   ```
   Confirm `/api/health` reports:
   - `"database": "connected"`
   - `"database_engine": "postgresql"` (when using RDS)
   - `"aws_connected": true`
   - `"storage_mode": "s3"` (when S3 is enabled)
   - `"ai_vision_connected": true`

2. **Test real-time WebSocket:**
   - Open the dashboard in two browser tabs.
   - Corroborate or expire a hazard in Tab 1 -> verify Tab 2 updates immediately without refreshing.

3. **Test Computer Vision + S3 upload:**
   - Open the **Live Detection** page in the dashboard.
   - Upload a short road video (`.mp4`).
   - Verify bounding boxes, ByteTrack IDs, fog severity score, and newly created hazard cards appear.
   - Confirm objects appear in `s3://<MediaBucketName>/fogguard/` (raw video, annotated keyframes, `detection_summary.json`).

4. **Test CloudWatch metrics:**
   - Open AWS CloudWatch -> **Metrics** -> Custom namespace **`FogGuardAI`**.
   - Verify `InferenceLatencyMs`, `ObjectsDetected`, `FogSeverityScore`, and `HazardLifecycleEvents` appear.

5. **Clean up after demo (optional):**
   ```bash
   aws cloudformation delete-stack --stack-name fogguard-ai
   ```
   *(The S3 media bucket uses `DeletionPolicy: Retain` so uploaded artifacts are preserved until you manually empty and delete the bucket.)*
