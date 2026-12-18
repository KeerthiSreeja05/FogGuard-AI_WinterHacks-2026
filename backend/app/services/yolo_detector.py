"""Ultralytics YOLOv8 object detection and ByteTrack tracking service.

Supports CPU-compatible inference by default and automatically enables CUDA GPU
acceleration when available (or configured via YOLO_DEVICE).

Explicitly documents supported COCO road/animal classes so unsupported wildlife
(such as deer, elk, or moose) are never falsely claimed as supported classes.
"""

import base64
import os
import threading
import time
from pathlib import Path

import cv2
import numpy as np

from app.schemas.detection import BoundingBox, DetectionItem, FogAnalysisResult

ALLOWED_VIDEO_EXTENSIONS = [".mp4", ".avi", ".mov", ".mkv", ".webm"]
ALLOWED_IMAGE_EXTENSIONS = [".jpg", ".jpeg", ".png", ".webp", ".bmp"]
MAX_VIDEO_SIZE_MB = int(os.getenv("MAX_VIDEO_SIZE_MB", "100"))
DEFAULT_MODEL_NAME = os.getenv("YOLO_MODEL_PATH", str(Path(__file__).resolve().parents[2] / "yolov8n.pt"))

# COCO class IDs relevant to road-safety detection
ROAD_USER_CLASSES: dict[int, str] = {
    0: "person",
    1: "bicycle",
    2: "car",
    3: "motorcycle",
    5: "bus",
    6: "train",
    7: "truck",
}

COCO_ANIMAL_CLASSES: dict[int, str] = {
    14: "bird",
    15: "cat",
    16: "dog",
    17: "horse",
    18: "sheep",
    19: "cow",
    20: "elephant",
    21: "bear",
    22: "zebra",
    23: "giraffe",
}

SUPPORTED_CLASSES: dict[int, str] = {**ROAD_USER_CLASSES, **COCO_ANIMAL_CLASSES}
SUPPORTED_CLASS_IDS = sorted(SUPPORTED_CLASSES.keys())

DISPLAY_LABELS: dict[int, str] = {
    0: "Pedestrian",
    1: "Bicycle",
    2: "Car",
    3: "Motorcycle",
    5: "Bus",
    6: "Train",
    7: "Truck",
}

UNSUPPORTED_CLASS_NOTE = (
    "Pretrained YOLOv8n (COCO 80 classes) detects pedestrians, bicycles, cars, motorcycles, "
    "buses, trains, trucks, and 10 COCO animal classes (bird, cat, dog, horse, sheep, cow, "
    "elephant, bear, zebra, giraffe). Non-COCO wildlife such as deer, moose, or elk are NOT "
    "native classes in this pretrained model and require custom fine-tuning."
)

CATEGORY_COLORS_BGR: dict[str, tuple[int, int, int]] = {
    "vehicle": (255, 213, 0),      # Cyan in BGR (#00d5ff)
    "pedestrian": (71, 181, 255),  # Amber/Yellow in BGR (#ffb547)
    "animal": (101, 83, 255),      # Coral Red in BGR (#ff5365)
}


def _class_category(class_id: int) -> str:
    if class_id == 0:
        return "pedestrian"
    if class_id in COCO_ANIMAL_CLASSES:
        return "animal"
    return "vehicle"


class YoloDetectorService:
    """Thread-safe wrapper around Ultralytics YOLOv8 for frame & video inference."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._model = None
        self._model_name = os.path.basename(DEFAULT_MODEL_NAME)
        self._device = "cpu"
        self._gpu_available = False

    def _resolve_device(self) -> tuple[str, bool]:
        import torch

        gpu_ok = bool(torch.cuda.is_available())
        requested = os.getenv("YOLO_DEVICE", "").strip()
        if requested:
            if requested.startswith("cuda") and not gpu_ok:
                return "cpu", False
            return requested, gpu_ok
        return ("cuda:0" if gpu_ok else "cpu"), gpu_ok

    def _ensure_loaded(self) -> None:
        if self._model is not None:
            return
        from ultralytics import YOLO

        self._device, self._gpu_available = self._resolve_device()
        self._model = YOLO(DEFAULT_MODEL_NAME)
        self._model.to(self._device)

    def get_status(self) -> dict:
        gpu_ok = False
        device = self._device
        try:
            device, gpu_ok = self._resolve_device()
        except Exception:
            pass
        return {
            "ready": True,
            "model_name": self._model_name,
            "model_loaded": self._model is not None,
            "device": device,
            "gpu_available": gpu_ok,
            "tracking_supported": True,
            "supported_road_classes": ROAD_USER_CLASSES,
            "supported_animal_classes": COCO_ANIMAL_CLASSES,
            "unsupported_class_note": UNSUPPORTED_CLASS_NOTE,
            "max_video_size_mb": MAX_VIDEO_SIZE_MB,
            "allowed_video_extensions": ALLOWED_VIDEO_EXTENSIONS,
            "allowed_image_extensions": ALLOWED_IMAGE_EXTENSIONS,
        }

    def reset_tracker(self) -> None:
        """Reset Ultralytics predictor/tracker state between independent video uploads."""
        with self._lock:
            if self._model is not None and getattr(self._model, "predictor", None) is not None:
                self._model.predictor = None

    def detect_frame(
        self,
        frame_bgr: np.ndarray,
        *,
        conf: float = 0.25,
        track: bool = False,
    ) -> tuple[list[DetectionItem], float]:
        """Run YOLOv8 inference (optionally with ByteTrack) on a single BGR frame."""
        height, width = frame_bgr.shape[:2]
        with self._lock:
            self._ensure_loaded()
            assert self._model is not None
            t0 = time.perf_counter()
            if track:
                results = self._model.track(
                    frame_bgr,
                    persist=True,
                    tracker="bytetrack.yaml",
                    conf=conf,
                    classes=SUPPORTED_CLASS_IDS,
                    device=self._device,
                    verbose=False,
                )
            else:
                results = self._model.predict(
                    frame_bgr,
                    conf=conf,
                    classes=SUPPORTED_CLASS_IDS,
                    device=self._device,
                    verbose=False,
                )
            elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)

        detections: list[DetectionItem] = []
        if not results or results[0].boxes is None:
            return detections, elapsed_ms

        boxes = results[0].boxes
        xyxy_list = boxes.xyxy.cpu().tolist()
        cls_list = boxes.cls.cpu().tolist()
        conf_list = boxes.conf.cpu().tolist()
        id_list = boxes.id.cpu().tolist() if boxes.id is not None else [None] * len(cls_list)

        for coords, cls_raw, score_raw, track_raw in zip(xyxy_list, cls_list, conf_list, id_list):
            class_id = int(cls_raw)
            if class_id not in SUPPORTED_CLASSES:
                continue
            class_name = SUPPORTED_CLASSES[class_id]
            display_label = DISPLAY_LABELS.get(class_id, class_name.capitalize())
            category = _class_category(class_id)
            x1, y1, x2, y2 = [int(round(v)) for v in coords]
            x1 = max(0, min(width - 1, x1))
            y1 = max(0, min(height - 1, y1))
            x2 = max(0, min(width, x2))
            y2 = max(0, min(height, y2))

            score = round(float(score_raw), 4)
            track_id = int(track_raw) if track_raw is not None else None
            detections.append(
                DetectionItem(
                    class_id=class_id,
                    class_name=class_name,
                    display_label=display_label,
                    category=category,
                    confidence=score,
                    confidence_pct=int(round(score * 100)),
                    track_id=track_id,
                    bbox=BoundingBox(
                        x1=x1,
                        y1=y1,
                        x2=x2,
                        y2=y2,
                        x1_norm=round(x1 / max(1, width), 4),
                        y1_norm=round(y1 / max(1, height), 4),
                        x2_norm=round(x2 / max(1, width), 4),
                        y2_norm=round(y2 / max(1, height), 4),
                    ),
                )
            )

        return detections, elapsed_ms

    @staticmethod
    def annotate_frame(
        frame_bgr: np.ndarray,
        detections: list[DetectionItem],
        fog: FogAnalysisResult,
        max_width: int = 960,
    ) -> str:
        """Draw bounding boxes, labels, and fog overlay onto frame and encode as JPEG data URL."""
        canvas = frame_bgr.copy()
        h, w = canvas.shape[:2]

        for det in detections:
            color = CATEGORY_COLORS_BGR.get(det.category, (255, 213, 0))
            b = det.bbox
            cv2.rectangle(canvas, (b.x1, b.y1), (b.x2, b.y2), color, 2)

            label = det.display_label
            if det.track_id is not None:
                label += f" #{det.track_id}"
            label += f" {det.confidence_pct}%"

            (tw, th), baseline = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.55, 2)
            label_y = max(th + 8, b.y1)
            cv2.rectangle(
                canvas,
                (b.x1, label_y - th - 8),
                (min(w, b.x1 + tw + 8), label_y + baseline - 2),
                color,
                -1,
            )
            cv2.putText(
                canvas,
                label,
                (b.x1 + 4, label_y - 4),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.55,
                (16, 20, 28),
                2,
                cv2.LINE_AA,
            )

        # Subtle HUD banner showing image-based fog estimate
        hud = f"Fog: {fog.fog_severity} ({fog.fog_score}/100) | Image-based estimate"
        (hw, hh), _ = cv2.getTextSize(hud, cv2.FONT_HERSHEY_SIMPLEX, 0.55, 2)
        cv2.rectangle(canvas, (10, 10), (min(w - 10, 24 + hw), 24 + hh), (13, 22, 38), -1)
        cv2.putText(
            canvas,
            hud,
            (17, 18 + hh),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55,
            (255, 213, 0),
            2,
            cv2.LINE_AA,
        )

        if w > max_width:
            scale = max_width / float(w)
            canvas = cv2.resize(canvas, (max_width, max(1, int(round(h * scale)))), interpolation=cv2.INTER_AREA)

        ok, encoded = cv2.imencode(".jpg", canvas, [int(cv2.IMWRITE_JPEG_QUALITY), 82])
        if not ok:
            raise RuntimeError("Failed to encode annotated JPEG frame")
        b64 = base64.b64encode(encoded.tobytes()).decode("ascii")
        return f"data:image/jpeg;base64,{b64}"


yolo_detector = YoloDetectorService()
