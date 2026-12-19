# FogGuard AI — Final Demo Script (AWS Winter Hacks 2026)

Target duration: **5 minutes**.

## 1. Opening Problem & Overview (30s)
- Explain the problem: fog and low-visibility conditions sharply reduce reaction time for drivers, creating pile-up and collision risk.
- Introduce **FogGuard AI**: predictive, collaborative road intelligence combining **YOLOv8n + ByteTrack** object detection, **OpenCV** fog analysis, a transparent **Hazard Trust Network**, and **AWS cloud infrastructure**.

## 2. Dashboard Walkthrough (1 min)
- Show the **Overview** dashboard: live KPIs (Active Vehicles, Active Hazards, High-Risk Zones, Verified Reports), real-time backend/WebSocket connection status, and live hazard alerts.
- Open **Live Map / Hazard Intelligence Map**: show geographically plotted hazards and risk levels.
- Briefly highlight **Fog Analytics** & **Fleet Monitoring** views across the 9 dashboard pages.

## 3. Real-Time Computer Vision Pipeline (1 min 15s)
- Navigate to **Live Detection / Video Processing**.
- Upload a short road video clip (`.mp4`).
- Point out:
  - Real **YOLOv8n + ByteTrack** inference with tracking IDs and confidence scores.
  - **OpenCV image-based fog analysis** (contrast, sharpness, dark channel, visibility index).
  - Deduplicated hazard events automatically created and pushed over WebSockets.
- Note honestly that pretrained COCO `yolov8n.pt` covers road users and 10 animal classes (not deer/elk/moose without custom fine-tuning) and fog scores are image-based estimates rather than calibrated metres.

## 4. Hazard Trust Network (1 min 15s)
- Open the **Hazard Trust Network** page.
- Select a hazard and walk through its transparent rule-based trust score breakdown (confidence, freshness, independent corroboration, conflicts).
- Trigger an action live:
  1. **Corroborate** from a second vehicle -> trust score increases and status upgrades in real time.
  2. **Conflict / Clear** or **Expire stale** -> demonstrate lifecycle audit timeline and instant WebSocket sync across tabs.

## 5. AWS Cloud Architecture & Live Verification (1 min)
- Open `GET /api/health` in a browser tab (or show terminal output from `./infra/scripts/smoke-test.sh`).
- Highlight the cloud integration status:
  - **Amazon EC2** hosting the containerized FastAPI + YOLOv8 backend & Nginx WebSocket proxy.
  - **Amazon RDS (PostgreSQL 16)** replacing local SQLite for durable cloud persistence.
  - **Amazon S3** storing uploaded road videos, annotated keyframes, and detection JSON summaries.
  - **Amazon CloudWatch** capturing custom metrics under the `FogGuardAI` namespace (`InferenceLatencyMs`, `ObjectsDetected`, `FogSeverityScore`, `HazardLifecycleEvents`).
  - **AWS IoT Core** publishing MQTT hazard alerts to `fogguard/hazards/alerts` for connected vehicles.
- Show `docs/AWS_ARCHITECTURE.md` Mermaid diagram as the closing visual summary.
