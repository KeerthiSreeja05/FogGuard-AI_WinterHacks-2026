# FogGuard AI — AWS Cloud Architecture

> **Status:** Code-ready optional AWS integrations, Docker containers, Nginx WebSocket reverse proxy, and CloudFormation IaC are implemented in this repository. Local SQLite development continues to work unchanged with AWS flags disabled by default.

## Architecture Diagram

```mermaid
flowchart LR
    User["User / Browser\n(React + Vite SPA)"]
    Vehicle["Connected Vehicle /\nEdge Client"]
    CF["Amazon CloudFront\n(HTTPS / Static CDN)"]
    S3Web["Amazon S3\n(Frontend Build)"]
    Nginx["EC2 Reverse Proxy\n(Nginx · TLS / WSS)"]
    API["FastAPI Backend\n(EC2 Docker · YOLOv8n + OpenCV + ByteTrack)"]
    RDS[("Amazon RDS\nPostgreSQL 16")]
    S3Media[("Amazon S3\nVideos, Keyframes & JSON")]
    CW["Amazon CloudWatch\nLogs, Metrics & Alarms"]
    IoT["AWS IoT Core\nMQTT Topics"]

    User -->|"HTTPS"| CF --> S3Web
    User -->|"REST /api/* & WSS /ws/live"| Nginx --> API
    API -->|"SQLAlchemy ORM"| RDS
    API -->|"boto3 S3 (Optional)"| S3Media
    API -->|"boto3 CloudWatch (Optional)"| CW
    API -->|"boto3 IoT Data (Optional)"| IoT
    IoT -->|"fogguard/hazards/alerts"| Vehicle
```

## AWS Services & Responsibilities

| AWS Service | Role in FogGuard AI | Repository Implementation | Enable Flag |
|---|---|---|---|
| **Amazon EC2** | Runs Dockerized FastAPI backend, YOLOv8n + ByteTrack inference, OpenCV fog analyzer, and WebSocket server | `backend/Dockerfile`, `docker-compose.yml`, `infra/cloudformation/fogguard-stack.yaml` | Always (prod host) |
| **Amazon RDS (PostgreSQL 16)** | Durable cloud database for hazards, vehicle reports, audit timelines, alerts, and fleet vehicles | `backend/app/database.py` (pooling + `postgres://` normalization) | `DATABASE_URL=postgresql://...` |
| **Amazon S3** | Private encrypted storage for uploaded road videos, annotated keyframes, and detection JSON summaries (30-day lifecycle on media) | `backend/app/services/s3_service.py` | `S3_ENABLED=true`, `S3_BUCKET_NAME=...` |
| **Amazon CloudWatch** | Custom metrics (`FogGuardAI` namespace: `InferenceLatencyMs`, `ObjectsDetected`, `FogSeverityScore`, `HazardsCreated`, `HazardLifecycleEvents`, `HazardTrustScore`, `HazardRiskLevel`) + EC2 CPU alarm + log group | `backend/app/services/cloudwatch_service.py`, `infra/cloudformation/fogguard-stack.yaml` | `CLOUDWATCH_ENABLED=true` |
| **AWS IoT Core** | Optional MQTT event publishing (`fogguard/hazards/alerts`, `fogguard/hazards/events`, `fogguard/detections/summary`) for connected vehicles | `backend/app/services/iot_service.py` | `AWS_IOT_ENABLED=true`, `AWS_IOT_ENDPOINT=...` |
| **Amazon S3 + CloudFront** | Global static hosting for the compiled React + Vite dashboard (`dist/`) with HTTPS | `infra/scripts/deploy-frontend-s3.sh` | Optional (alternative: EC2 Nginx container) |

## Real-Time Communication Flow

1. **In-browser dashboard live updates:** `src/services/api.ts` derives `WS_BASE_URL` automatically from `VITE_API_BASE_URL`:
   - `http://localhost:8000` -> `ws://localhost:8000/ws/live`
   - `https://api.your-domain.com` -> `wss://api.your-domain.com/ws/live`
2. **Reverse proxy:** `deploy/nginx.conf` configures `Upgrade`, `Connection "upgrade"`, and extended timeouts (`3600s`) on `/ws/live`, plus `client_max_body_size 110M` and `180s` timeouts on `/api/` for video inference.
3. **Connected vehicle fan-out:** When a hazard is created, corroborated, conflicted, or expired, `backend/app/routes/hazards.py` broadcasts to WebSocket clients **and** optionally publishes to AWS IoT Core MQTT topics.

## Design Guarantees

- **Zero breaking changes to local dev:** `boto3` is imported lazily inside each AWS service wrapper. When AWS flags are `false`, all API endpoints operate on local SQLite with no AWS credentials required.
- **Graceful degradation:** If S3, CloudWatch, or IoT Core calls fail transiently, errors are logged and the REST/WebSocket response still succeeds.
- **Least-privilege IAM:** The EC2 instance profile (`BackendRole` in `fogguard-stack.yaml`) grants only scoped S3 read/write on the media bucket, CloudWatch Logs/Metrics write, and `iot:Publish` on `topic/fogguard/*`.
- **Database security:** RDS PostgreSQL is `PubliclyAccessible: false`, encrypted at rest, with ingress restricted strictly to `AppSecurityGroup` on port `5432`.

## S3 Key Layout

```text
s3://<S3_BUCKET_NAME>/fogguard/
├── uploaded-videos/YYYY/MM/DD/<session_id>/<filename>
├── uploaded-frames/YYYY/MM/DD/<session_id>/<filename>
├── annotated-frames/YYYY/MM/DD/<session_id>/annotated.jpg | keyframe_<n>_f<idx>.jpg
└── detections/YYYY/MM/DD/<session_id>/detection_summary.json
```

## Estimated AWS Hackathon / Demo Cost (us-east-1)

| Resource | Tier | Approx. Cost |
|---|---|---|
| EC2 (`t3.medium`, CPU YOLOv8n) | On-demand | ~$0.04/hr (~$30/mo) |
| RDS (`db.t3.micro`, 20 GB gp3) | Free-tier eligible / On-demand | $0 (free tier) or ~$15/mo |
| S3 (media + frontend) | < 5 GB demo data | < $1/mo |
| CloudWatch (logs + 7 custom metrics) | Free tier eligible | < $2/mo |
| AWS IoT Core | Low-volume demo MQTT | < $1/mo |

*Remember to delete the CloudFormation stack after the demo if you don't need it running continuously.*
