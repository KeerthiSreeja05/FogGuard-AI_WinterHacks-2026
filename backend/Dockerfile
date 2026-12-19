FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    BACKEND_HOST=0.0.0.0 \
    BACKEND_PORT=8000

WORKDIR /app

# OpenCV headless runtime dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    libglib2.0-0 \
    libgl1 \
    curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt requirements-aws.txt ./
RUN pip install --upgrade pip \
    && pip install -r requirements.txt -r requirements-aws.txt

COPY . .

# Replace Git LFS pointer with real YOLOv8n weights if the copied file is tiny (<1MB)
RUN if [ -f /app/yolov8n.pt ] && [ "$(wc -c < /app/yolov8n.pt)" -lt 1000000 ]; then \
      rm -f /app/yolov8n.pt; \
    fi

# Pre-download yolov8n.pt at image build time when absent so cold starts are fast
RUN python -c "from ultralytics import YOLO; YOLO('/app/yolov8n.pt')" || true

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD curl -fsS http://127.0.0.1:8000/api/health || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips=*"]
