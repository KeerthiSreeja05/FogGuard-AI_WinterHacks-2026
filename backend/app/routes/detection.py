"""Computer vision endpoints for YOLO object detection, OpenCV fog analysis, and hazard emission."""

import os
import tempfile
import time
import uuid
from collections import defaultdict
from pathlib import Path
from typing import Literal

import cv2
import numpy as np
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.detection import (
    AnnotatedFrameItem,
    ClassSummaryItem,
    DetectionItem,
    DetectionStatusResponse,
    FogAnalysisResult,
    FrameAnalysisResponse,
    VideoProcessingResponse,
)
from app.services import fog_analyzer, hazard_service
from app.services.cloudwatch_service import cloudwatch_service
from app.services.iot_service import iot_service
from app.services.s3_service import s3_service
from app.services.yolo_detector import (
    ALLOWED_IMAGE_EXTENSIONS,
    ALLOWED_VIDEO_EXTENSIONS,
    MAX_VIDEO_SIZE_MB,
    UNSUPPORTED_CLASS_NOTE,
    yolo_detector,
)
from app.websocket.manager import manager

router = APIRouter(prefix="/api/detection", tags=["Computer Vision & Detection"])

CHUNK_SIZE = 1024 * 1024  # 1 MB streaming chunks
MAX_IMAGE_SIZE_BYTES = 15 * 1024 * 1024
MAX_ANALYZED_FRAMES = 60
MAX_RETURNED_ANNOTATED_FRAMES = 10


def _validate_extension(filename: str | None, allowed: list[str]) -> str:
    if not filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file must include a filename.",
        )
    ext = Path(filename).suffix.lower()
    if ext not in allowed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file extension '{ext or 'none'}'. Allowed: {', '.join(allowed)}",
        )
    return ext


def _new_session_id() -> str:
    return f"DET-{uuid.uuid4().hex[:8].upper()}"


async def _broadcast_events(events: list[tuple[str, dict]]) -> None:
    for event_name, payload in events:
        await manager.broadcast_json(event_name, payload)
        subtopic = "hazards/alerts" if event_name == "hazard_warning" else "hazards/events"
        iot_service.publish_event(subtopic, event_name, payload)


@router.get("/status", response_model=DetectionStatusResponse)
def get_detection_status() -> DetectionStatusResponse:
    """Return YOLO model status, compute device, supported classes, and upload limits."""
    return DetectionStatusResponse(**yolo_detector.get_status())


@router.post("/process-frame", response_model=FrameAnalysisResponse)
async def process_frame(
    file: UploadFile = File(...),
    confidence: float = Query(default=0.25, ge=0.05, le=0.95),
    enable_tracking: bool = Query(default=False),
    reset_tracker: bool = Query(default=False),
    persist_media: bool = Query(default=True),
    include_annotated: bool = Query(default=True),
    vehicle_id: str = Query(default="FG-101", min_length=2, max_length=32),
    location: str | None = Query(default=None, max_length=160),
    location_status: Literal["provided", "simulated", "missing"] | None = Query(default=None),
    map_x: float | None = Query(default=None, ge=0.0, le=100.0),
    map_y: float | None = Query(default=None, ge=0.0, le=100.0),
    create_hazards: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> FrameAnalysisResponse:
    """Run YOLOv8 detection (optional ByteTrack) and OpenCV fog analysis on a road or live camera frame."""
    _validate_extension(file.filename, ALLOWED_IMAGE_EXTENSIONS)
    if file.content_type and not (
        file.content_type.startswith("image/") or file.content_type == "application/octet-stream"
    ):
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=f"Unsupported media type '{file.content_type}'. Expected an image.",
        )

    raw = await file.read(MAX_IMAGE_SIZE_BYTES + 1)
    if not raw:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded image is empty.")
    if len(raw) > MAX_IMAGE_SIZE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Image exceeds the 15 MB limit.",
        )

    arr = np.frombuffer(raw, dtype=np.uint8)
    frame_bgr = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if frame_bgr is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Could not decode image file.",
        )

    if reset_tracker:
        yolo_detector.reset_tracker()
        fog_analyzer.set_last_camera_gray(None)

    session_id = _new_session_id()
    detections, inference_ms = yolo_detector.detect_frame(
        frame_bgr,
        conf=confidence,
        track=enable_tracking,
    )
    prev_gray = fog_analyzer.get_last_camera_gray() if enable_tracking else None
    fog_result, next_gray = fog_analyzer.analyze_frame(frame_bgr, prev_gray=prev_gray)
    if enable_tracking:
        fog_analyzer.set_last_camera_gray(next_gray)
    analysis_source = "live_camera_analysis" if enable_tracking else "uploaded_media_analysis"
    fog_analyzer.record_latest_analysis(
        file.filename or ("live-camera" if enable_tracking else "frame"),
        fog_result,
        source=analysis_source,
    )

    created_hazards = []
    if create_hazards and detections:
        best_by_class: dict[str, DetectionItem] = {}
        for d in detections:
            prev = best_by_class.get(d.class_name)
            if prev is None or d.confidence > prev.confidence:
                best_by_class[d.class_name] = d
        candidates = [
            {
                "object_class": d.class_name,
                "display_label": d.display_label,
                "confidence_pct": d.confidence_pct,
                "tracking_id": d.track_id,
                "timestamp_sec": 0.0,
            }
            for d in best_by_class.values()
        ]
        created_hazards, ws_events = hazard_service.ingest_detection_hazards(
            db,
            session_id=session_id,
            candidates=candidates,
            vehicle_id=vehicle_id,
            location=location,
            location_status=location_status,
            map_x=map_x,
            map_y=map_y,
        )
        await _broadcast_events(ws_events)

    annotated_b64 = (
        yolo_detector.annotate_frame(frame_bgr, detections, fog_result)
        if include_annotated
        else ""
    )
    if persist_media and s3_service.enabled:
        s3_service.upload_bytes(
            raw,
            category="uploaded-frames",
            session_id=session_id,
            filename=file.filename or "frame.jpg",
            content_type=file.content_type or "image/jpeg",
        )
        if annotated_b64:
            s3_service.upload_data_url_jpeg(
                annotated_b64,
                session_id=session_id,
                filename="annotated.jpg",
            )
    cloudwatch_service.record_detection_metrics(
        mode="camera" if enable_tracking else "frame",
        inference_ms=inference_ms,
        detections_count=len(detections),
        fog_score=fog_result.fog_score,
        hazards_created=len(created_hazards),
    )
    status_info = yolo_detector.get_status()
    height, width = frame_bgr.shape[:2]

    return FrameAnalysisResponse(
        session_id=session_id,
        filename=file.filename or "frame",
        width=width,
        height=height,
        model_name=status_info["model_name"],
        device=status_info["device"],
        inference_time_ms=inference_ms,
        total_detections=len(detections),
        detections=detections,
        fog=fog_result,
        annotated_image_base64=annotated_b64,
        created_hazards=created_hazards,
        is_real_inference=True,
    )


@router.post("/process-video", response_model=VideoProcessingResponse)
async def process_video(
    file: UploadFile = File(...),
    frame_stride: int = Query(default=5, ge=1, le=30),
    confidence: float = Query(default=0.25, ge=0.05, le=0.95),
    enable_tracking: bool = Query(default=True),
    vehicle_id: str = Query(default="FG-101", min_length=2, max_length=32),
    location: str | None = Query(default=None, max_length=160),
    location_status: Literal["provided", "simulated", "missing"] | None = Query(default=None),
    map_x: float | None = Query(default=None, ge=0.0, le=100.0),
    map_y: float | None = Query(default=None, ge=0.0, le=100.0),
    create_hazards: bool = Query(default=True),
    db: Session = Depends(get_db),
) -> VideoProcessingResponse:
    """Stream an uploaded road video, run YOLO + fog analysis, and emit deduplicated hazard events."""
    ext = _validate_extension(file.filename, ALLOWED_VIDEO_EXTENSIONS)
    if file.content_type and not (
        file.content_type.startswith("video/") or file.content_type == "application/octet-stream"
    ):
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=f"Unsupported media type '{file.content_type}'. Expected a video file.",
        )

    session_id = _new_session_id()
    max_bytes = MAX_VIDEO_SIZE_MB * 1024 * 1024
    temp_path: str | None = None
    cap: cv2.VideoCapture | None = None

    try:
        total_bytes = 0
        with tempfile.NamedTemporaryFile(delete=False, suffix=ext, prefix="fogguard_") as tmp:
            temp_path = tmp.name
            while True:
                chunk = await file.read(CHUNK_SIZE)
                if not chunk:
                    break
                total_bytes += len(chunk)
                if total_bytes > max_bytes:
                    raise HTTPException(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        detail=f"Video exceeds the maximum allowed size of {MAX_VIDEO_SIZE_MB} MB.",
                    )
                tmp.write(chunk)

        if total_bytes == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Uploaded video file is empty.",
            )

        cap = cv2.VideoCapture(temp_path)
        if not cap.isOpened():
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Could not open uploaded video stream. Ensure the codec/container is valid.",
            )

        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
        fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
        if fps <= 0.0 or fps > 240.0:
            fps = 30.0
        reported_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)

        effective_stride = frame_stride
        if reported_frames > 0 and (reported_frames / effective_stride) > MAX_ANALYZED_FRAMES:
            effective_stride = max(effective_stride, (reported_frames + MAX_ANALYZED_FRAMES - 1) // MAX_ANALYZED_FRAMES)

        yolo_detector.reset_tracker()

        t_start = time.perf_counter()
        frame_idx = 0
        frames_processed = 0
        prev_gray = None
        all_fog_results: list[FogAnalysisResult] = []
        unique_track_ids: set[int] = set()
        # Deduplicate hazard candidates across frames by track_id (or class when untracked)
        tracked_candidates: dict[tuple[str, int | None], dict] = {}
        class_agg: dict[str, dict] = defaultdict(
            lambda: {
                "display_label": "",
                "category": "",
                "count": 0,
                "tracks": set(),
                "confs": [],
            }
        )
        sampled_records: list[tuple[int, float, np.ndarray, list[DetectionItem], FogAnalysisResult]] = []

        while True:
            ok, frame_bgr = cap.read()
            if not ok or frame_bgr is None:
                break

            if width == 0 or height == 0:
                height, width = frame_bgr.shape[:2]

            if frame_idx % effective_stride == 0 and frames_processed < MAX_ANALYZED_FRAMES:
                detections, _ = yolo_detector.detect_frame(
                    frame_bgr,
                    conf=confidence,
                    track=enable_tracking,
                )
                fog_res, prev_gray = fog_analyzer.analyze_frame(frame_bgr, prev_gray=prev_gray)
                all_fog_results.append(fog_res)
                timestamp_sec = round(frame_idx / fps, 2)

                for det in detections:
                    if det.track_id is not None:
                        unique_track_ids.add(det.track_id)
                    entry = class_agg[det.class_name]
                    entry["display_label"] = det.display_label
                    entry["category"] = det.category
                    entry["count"] += 1
                    entry["confs"].append(det.confidence)
                    if det.track_id is not None:
                        entry["tracks"].add(det.track_id)

                    dedup_key = (det.class_name, det.track_id)
                    existing_cand = tracked_candidates.get(dedup_key)
                    if existing_cand is None or det.confidence_pct > existing_cand["confidence_pct"]:
                        tracked_candidates[dedup_key] = {
                            "object_class": det.class_name,
                            "display_label": det.display_label,
                            "confidence_pct": det.confidence_pct,
                            "tracking_id": det.track_id,
                            "timestamp_sec": timestamp_sec,
                        }

                sampled_records.append((frame_idx, timestamp_sec, frame_bgr.copy(), detections, fog_res))
                frames_processed += 1

            frame_idx += 1

        if frames_processed == 0:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="No readable video frames found in uploaded file.",
            )

        total_inference_ms = round((time.perf_counter() - t_start) * 1000.0, 2)
        avg_frame_ms = round(total_inference_ms / max(1, frames_processed), 2)
        total_frames = max(reported_frames, frame_idx)
        duration_sec = round(total_frames / fps, 2)

        selected_indices: set[int] = set()
        if len(sampled_records) <= MAX_RETURNED_ANNOTATED_FRAMES:
            selected_indices = set(range(len(sampled_records)))
        else:
            step = (len(sampled_records) - 1) / float(MAX_RETURNED_ANNOTATED_FRAMES - 1)
            for k in range(MAX_RETURNED_ANNOTATED_FRAMES):
                selected_indices.add(int(round(k * step)))
            peak_det_idx = max(range(len(sampled_records)), key=lambda i: len(sampled_records[i][3]))
            selected_indices.add(peak_det_idx)

        annotated_frames: list[AnnotatedFrameItem] = []
        for i in sorted(selected_indices)[:MAX_RETURNED_ANNOTATED_FRAMES]:
            f_idx, ts, img_bgr, dets, fog_res = sampled_records[i]
            annotated_b64 = yolo_detector.annotate_frame(img_bgr, dets, fog_res)
            annotated_frames.append(
                AnnotatedFrameItem(
                    frame_index=f_idx,
                    timestamp_sec=ts,
                    image_base64=annotated_b64,
                    detections=dets,
                    fog=fog_res,
                )
            )

        sampled_records.clear()

        class_summaries = [
            ClassSummaryItem(
                class_name=cls_name,
                display_label=info["display_label"],
                category=info["category"],
                total_detections=info["count"],
                unique_tracks=len(info["tracks"]),
                max_confidence=round(max(info["confs"]), 4),
                avg_confidence=round(sum(info["confs"]) / len(info["confs"]), 4),
            )
            for cls_name, info in sorted(
                class_agg.items(), key=lambda kv: kv[1]["count"], reverse=True
            )
        ]
        total_detections = sum(c.total_detections for c in class_summaries)

        overall_fog = fog_analyzer.aggregate_video_fog(all_fog_results)
        fog_analyzer.record_latest_analysis(file.filename or "uploaded-video", overall_fog)

        # Convert top deduplicated tracked detections into structured hazard events (up to 5 highest-confidence tracks)
        created_hazards = []
        if create_hazards and tracked_candidates:
            top_candidates = sorted(
                tracked_candidates.values(),
                key=lambda c: c["confidence_pct"],
                reverse=True,
            )[:5]
            created_hazards, ws_events = hazard_service.ingest_detection_hazards(
                db,
                session_id=session_id,
                candidates=top_candidates,
                vehicle_id=vehicle_id,
                location=location,
                location_status=location_status,
                map_x=map_x,
                map_y=map_y,
            )
            await _broadcast_events(ws_events)

        status_info = yolo_detector.get_status()
        limitations = [
            UNSUPPORTED_CLASS_NOTE,
            "Fog severity and visibility index are uncalibrated image-based estimates (not physical metre distances).",
            f"Processed every {effective_stride} frame(s) up to {MAX_ANALYZED_FRAMES} frames on {status_info['device'].upper()}.",
        ]

        if s3_service.enabled and temp_path:
            s3_service.upload_file(
                temp_path,
                category="uploaded-videos",
                session_id=session_id,
                filename=file.filename or f"video{ext}",
                content_type=file.content_type or "video/mp4",
            )
            for idx, af in enumerate(annotated_frames[:5]):
                s3_service.upload_data_url_jpeg(
                    af.image_base64,
                    session_id=session_id,
                    filename=f"keyframe_{idx + 1}_f{af.frame_index}.jpg",
                )
            s3_service.upload_json(
                {
                    "session_id": session_id,
                    "filename": file.filename or "uploaded-video",
                    "frames_processed": frames_processed,
                    "total_detections": total_detections,
                    "unique_tracked_objects": len(unique_track_ids),
                    "overall_fog": overall_fog.model_dump(mode="json"),
                    "class_summaries": [c.model_dump(mode="json") for c in class_summaries],
                    "hazards_created": [h.hazard_id for h in created_hazards],
                },
                session_id=session_id,
                filename="detection_summary.json",
            )

        cloudwatch_service.record_detection_metrics(
            mode="video",
            inference_ms=total_inference_ms,
            detections_count=total_detections,
            fog_score=overall_fog.fog_score,
            hazards_created=len(created_hazards),
        )

        detection_event_payload = {
            "session_id": session_id,
            "filename": file.filename or "uploaded-video",
            "frames_processed": frames_processed,
            "total_detections": total_detections,
            "unique_tracked_objects": len(unique_track_ids),
            "hazards_created": len(created_hazards),
            "fog_severity": overall_fog.fog_severity,
            "fog_score": overall_fog.fog_score,
            "is_real_inference": True,
        }
        await manager.broadcast_json("detection_completed", detection_event_payload)
        iot_service.publish_event("detections/summary", "detection_completed", detection_event_payload)

        return VideoProcessingResponse(
            session_id=session_id,
            filename=file.filename or "uploaded-video",
            file_size_bytes=total_bytes,
            width=width,
            height=height,
            fps=round(fps, 2),
            total_frames=total_frames,
            duration_sec=duration_sec,
            frames_processed=frames_processed,
            frame_stride=effective_stride,
            tracking_enabled=enable_tracking,
            model_name=status_info["model_name"],
            device=status_info["device"],
            total_inference_time_ms=total_inference_ms,
            avg_frame_inference_ms=avg_frame_ms,
            total_detections=total_detections,
            unique_tracked_objects=len(unique_track_ids),
            class_summaries=class_summaries,
            overall_fog=overall_fog,
            annotated_frames=annotated_frames,
            created_hazards=created_hazards,
            is_real_inference=True,
            limitations=limitations,
        )
    finally:
        if cap is not None:
            cap.release()
        if temp_path and os.path.exists(temp_path):
            try:
                os.remove(temp_path)
            except OSError:
                pass
