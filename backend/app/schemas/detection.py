"""Pydantic schemas for real YOLO object detection and OpenCV fog analysis."""

from pydantic import BaseModel, Field

from app.schemas.hazard import HazardResponse


class BoundingBox(BaseModel):
    """Pixel and normalized bounding box coordinates."""

    x1: int
    y1: int
    x2: int
    y2: int
    x1_norm: float = Field(ge=0.0, le=1.0)
    y1_norm: float = Field(ge=0.0, le=1.0)
    x2_norm: float = Field(ge=0.0, le=1.0)
    y2_norm: float = Field(ge=0.0, le=1.0)


class DetectionItem(BaseModel):
    """Single detected object from YOLO inference."""

    class_id: int
    class_name: str
    display_label: str
    category: str
    confidence: float = Field(ge=0.0, le=1.0)
    confidence_pct: int = Field(ge=0, le=100)
    track_id: int | None = None
    bbox: BoundingBox


class FogIndicators(BaseModel):
    """OpenCV visual indicators measured on road frames."""

    rms_contrast: float
    edge_sharpness: float
    dark_channel_mean: float
    mean_saturation: float
    mean_luminance: float
    frame_delta: float | None = None


class FogAnalysisResult(BaseModel):
    """Uncalibrated image-based fog and visibility degradation estimate."""

    fog_severity: str
    fog_score: int = Field(ge=0, le=100)
    visibility_index: int = Field(ge=0, le=100)
    is_calibrated_meters: bool = False
    image_based_estimate: str
    indicators: FogIndicators
    explanation: str


class AnnotatedFrameItem(BaseModel):
    """Annotated video keyframe with JPEG data URL and per-frame telemetry."""

    frame_index: int
    timestamp_sec: float
    image_base64: str
    detections: list[DetectionItem]
    fog: FogAnalysisResult


class ClassSummaryItem(BaseModel):
    """Aggregated detection metrics per detected object class across a video."""

    class_name: str
    display_label: str
    category: str
    total_detections: int
    unique_tracks: int
    max_confidence: float
    avg_confidence: float


class FrameAnalysisResponse(BaseModel):
    """Response payload for POST /api/detection/process-frame."""

    session_id: str
    filename: str
    width: int
    height: int
    model_name: str
    device: str
    inference_time_ms: float
    total_detections: int
    detections: list[DetectionItem]
    fog: FogAnalysisResult
    annotated_image_base64: str
    created_hazards: list[HazardResponse] = Field(default_factory=list)
    is_real_inference: bool = True


class VideoProcessingResponse(BaseModel):
    """Response payload for POST /api/detection/process-video."""

    session_id: str
    filename: str
    file_size_bytes: int
    width: int
    height: int
    fps: float
    total_frames: int
    duration_sec: float
    frames_processed: int
    frame_stride: int
    tracking_enabled: bool
    model_name: str
    device: str
    total_inference_time_ms: float
    avg_frame_inference_ms: float
    total_detections: int
    unique_tracked_objects: int
    class_summaries: list[ClassSummaryItem]
    overall_fog: FogAnalysisResult
    annotated_frames: list[AnnotatedFrameItem]
    created_hazards: list[HazardResponse] = Field(default_factory=list)
    is_real_inference: bool = True
    limitations: list[str]


class DetectionStatusResponse(BaseModel):
    """Model readiness, compute device, supported classes, and upload constraints."""

    ready: bool
    model_name: str
    model_loaded: bool
    device: str
    gpu_available: bool
    tracking_supported: bool
    supported_road_classes: dict[int, str]
    supported_animal_classes: dict[int, str]
    unsupported_class_note: str
    max_video_size_mb: int
    allowed_video_extensions: list[str]
    allowed_image_extensions: list[str]


class VisibilityAnalyzeResponse(BaseModel):
    """Response payload for GET /api/visibility/analyze."""

    has_analyzed_media: bool
    source: str
    filename: str | None = None
    is_calibrated_meters: bool = False
    fog_severity: str
    fog_score: int = Field(ge=0, le=100)
    visibility_index: int = Field(ge=0, le=100)
    image_based_estimate: str
    indicators: FogIndicators | None = None
    explanation: str
    analyzed_at: str | None = None
