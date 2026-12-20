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

## ☁️ AWS Cloud Services

FogGuard AI leverages AWS cloud infrastructure to support scalable deployment, data storage, application monitoring, and connected vehicle communication.

| AWS Service | Purpose |
|---|---|
| **Amazon EC2** | Hosts the FastAPI backend, AI processing services, and frontend using Docker. |
| **Amazon RDS (PostgreSQL)** | Provides managed relational database storage for application data. |
| **Amazon S3** | Stores uploaded road videos, annotated frames, and detection results. |
| **Amazon CloudWatch** | Monitors application logs, system performance, and CPU usage. |
| **AWS IAM** | Manages secure permissions and access to AWS resources. |
| **AWS Systems Manager (SSM)** | Supports EC2 instance management. |
| **AWS IoT Core** | Planned optional MQTT-based communication for connected vehicle hazard alerts. |

### AWS Architecture

The application uses Amazon EC2 to host its containerized services, Amazon RDS for database management, and Amazon S3 for media storage. CloudWatch supports monitoring, while IAM and Systems Manager support infrastructure management.

*Note: AWS IoT Core integration is optional and disabled by default. The actual deployment status of individual services depends on the deployed AWS configuration.*


## 🚀 Project Vision

To build a collaborative, AI-powered road intelligence platform that helps improve road awareness and hazard communication during foggy and low-visibility conditions.

 ## Developed For

AWS Winter Hacks 2026


