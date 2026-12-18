# 🌫️ FogGuard AI

### Predictive, Collaborative Road Intelligence for Low-Visibility Conditions

##  Project Overview

FogGuard AI is an AI-powered road safety system designed to detect road hazards in foggy and low-visibility conditions. It uses computer vision to identify potential obstacles and a collaborative vehicle reporting system to share hazard information with approaching vehicles.

The system aims to improve road awareness by providing timely hazard alerts and analyzing visibility conditions.

##  Key Features

- **Real-Time Object Detection:** Detects road objects using YOLOv8.
- **Video Processing:** Uses OpenCV to process road videos.
- **Hazard Tracking:** Identifies and tracks detected objects.
- **Collaborative Reporting:** Allows vehicles to report and share road hazards.
- **Hazard Trust Network:** Evaluates reports using confidence, freshness, and independent corroboration.
- **Live Alerts:** Provides notifications about detected and verified hazards.
- **Fog Analytics:** Analyzes fog and visibility conditions.
- **Hazard Intelligence Map:** Displays reported hazards geographically.

##  Technology Stack

| Component | Technologies |
|---|---|
| Frontend | React, TypeScript, Vite, Tailwind CSS |
| Backend | Python, FastAPI |
| Database | SQLite, SQLAlchemy |
| AI & Computer Vision | YOLOv8, OpenCV, PyTorch |
| Communication | REST API, WebSockets |


## ☁️ AWS Cloud Infrastructure

FogGuard AI is designed to leverage AWS cloud services for scalable processing, storage, deployment, and real-time communication.

**Planned AWS Services:**

- **Amazon EC2:** Host the FastAPI backend and AI processing services.
- **Amazon S3:** Store uploaded road videos, detection results, and annotated frames.
- **Amazon RDS:** Manage structured application data using a cloud-hosted database.
- **Amazon CloudWatch:** Monitor application performance, logs, and system health.
- **AWS IoT Core:** Enable secure communication between connected vehicles and the cloud, where applicable.

*Note: AWS cloud integration and deployment are planned as part of the ongoing development.*

## 🚀 Project Vision

To build a collaborative, AI-powered road intelligence platform that helps improve road awareness and hazard communication during foggy and low-visibility conditions.

 ## Developed For

AWS Winter Hacks 2026


