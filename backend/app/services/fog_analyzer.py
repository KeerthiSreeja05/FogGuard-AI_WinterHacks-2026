"""OpenCV + NumPy image-based fog and visibility degradation analysis service.

This service inspects visual cues (RMS contrast, Laplacian edge sharpness,
dark-channel haze veil, HSV saturation, luminance, and frame-to-frame changes).
It intentionally does NOT output calibrated visibility distances in metres,
because single-camera frames without depth/transmissometer ground truth only
support relative image-based estimates.
"""

from datetime import datetime, timezone

import cv2
import numpy as np

from app.schemas.detection import (
    FogAnalysisResult,
    FogIndicators,
    VisibilityAnalyzeResponse,
)

ANALYSIS_WIDTH = 640

_latest_analysis: VisibilityAnalyzeResponse | None = None
_last_camera_gray: np.ndarray | None = None


def _clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, value))


def _resize_for_analysis(frame_bgr: np.ndarray) -> np.ndarray:
    h, w = frame_bgr.shape[:2]
    if w <= ANALYSIS_WIDTH or w == 0:
        return frame_bgr
    scale = ANALYSIS_WIDTH / float(w)
    new_h = max(1, int(round(h * scale)))
    return cv2.resize(frame_bgr, (ANALYSIS_WIDTH, new_h), interpolation=cv2.INTER_AREA)


def _classify_fog_severity(fog_score: int) -> tuple[str, str]:
    if fog_score < 28:
        return (
            "Clear",
            "Image-based estimate: clear visual contrast and minimal atmospheric haze veil (uncalibrated; no metre distance claimed).",
        )
    if fog_score < 48:
        return (
            "Light Fog",
            "Image-based estimate: mild contrast softening and slight atmospheric veil (uncalibrated; no metre distance claimed).",
        )
    if fog_score < 68:
        return (
            "Moderate Fog",
            "Image-based estimate: noticeable contrast loss, reduced edge sharpness, and elevated haze veil (uncalibrated; no metre distance claimed).",
        )
    return (
        "Dense Fog",
        "Image-based estimate: severe visibility degradation with heavy atmospheric veil and low contrast (uncalibrated; no metre distance claimed).",
    )


def analyze_frame(
    frame_bgr: np.ndarray,
    prev_gray: np.ndarray | None = None,
) -> tuple[FogAnalysisResult, np.ndarray]:
    """Analyze a single BGR frame for contrast, haze indicators, and temporal change."""
    resized = _resize_for_analysis(frame_bgr)
    gray = cv2.cvtColor(resized, cv2.COLOR_BGR2GRAY)
    hsv = cv2.cvtColor(resized, cv2.COLOR_BGR2HSV)

    # 1. Image contrast & edge sharpness
    rms_contrast = float(np.std(gray))
    edge_sharpness = float(cv2.Laplacian(gray, cv2.CV_64F).var())

    # 2. Atmospheric haze proxy via minimum-channel dark channel
    min_channel = np.min(resized, axis=2)
    kernel = np.ones((15, 15), np.uint8)
    dark_channel = cv2.erode(min_channel, kernel)
    dark_channel_mean = float(np.mean(dark_channel))

    # 3. Color saturation compression & scene luminance
    mean_saturation = float(np.mean(hsv[:, :, 1]))
    mean_luminance = float(np.mean(gray))

    # 4. Frame-to-frame luminance delta when consecutive frames are supplied
    frame_delta: float | None = None
    if prev_gray is not None:
        ref = prev_gray
        if ref.shape != gray.shape:
            ref = cv2.resize(ref, (gray.shape[1], gray.shape[0]), interpolation=cv2.INTER_AREA)
        frame_delta = round(float(np.mean(np.abs(gray.astype(np.float32) - ref.astype(np.float32)))), 2)

    # Normalized degradation components
    contrast_loss = _clamp(1.0 - (rms_contrast / 62.0))
    edge_loss = _clamp(1.0 - (float(np.log1p(edge_sharpness)) / float(np.log1p(450.0))))
    haze_veil = _clamp((dark_channel_mean - 22.0) / 115.0)
    desaturation = _clamp(1.0 - (mean_saturation / 95.0))

    # Dark night scenes naturally have low dark-channel values; keep haze weight dominant in bright/grey scenes
    if mean_luminance < 45.0:
        combined = (0.40 * contrast_loss) + (0.30 * edge_loss) + (0.15 * haze_veil) + (0.15 * desaturation)
        night_note = " Low scene luminance detected (dark/nighttime conditions limit daytime haze separation)."
    else:
        combined = (0.30 * contrast_loss) + (0.20 * edge_loss) + (0.35 * haze_veil) + (0.15 * desaturation)
        night_note = ""

    fog_score = int(round(_clamp(combined) * 100))
    visibility_index = max(0, 100 - fog_score)
    severity, estimate = _classify_fog_severity(fog_score)

    delta_text = f", frame delta {frame_delta:.1f}" if frame_delta is not None else ""
    explanation = (
        f"Measured RMS contrast={rms_contrast:.1f}, edge sharpness={edge_sharpness:.1f}, "
        f"dark-channel haze mean={dark_channel_mean:.1f}, mean saturation={mean_saturation:.1f}, "
        f"luminance={mean_luminance:.1f}{delta_text}.{night_note}"
    )

    result = FogAnalysisResult(
        fog_severity=severity,
        fog_score=fog_score,
        visibility_index=visibility_index,
        is_calibrated_meters=False,
        image_based_estimate=estimate,
        indicators=FogIndicators(
            rms_contrast=round(rms_contrast, 2),
            edge_sharpness=round(edge_sharpness, 2),
            dark_channel_mean=round(dark_channel_mean, 2),
            mean_saturation=round(mean_saturation, 2),
            mean_luminance=round(mean_luminance, 2),
            frame_delta=frame_delta,
        ),
        explanation=explanation,
    )
    return result, gray


def aggregate_video_fog(frame_results: list[FogAnalysisResult]) -> FogAnalysisResult:
    """Aggregate frame-level OpenCV fog analyses into a video-level summary."""
    if not frame_results:
        return FogAnalysisResult(
            fog_severity="Clear",
            fog_score=0,
            visibility_index=100,
            is_calibrated_meters=False,
            image_based_estimate="Image-based estimate: no frames analyzed.",
            indicators=FogIndicators(
                rms_contrast=0.0,
                edge_sharpness=0.0,
                dark_channel_mean=0.0,
                mean_saturation=0.0,
                mean_luminance=0.0,
                frame_delta=None,
            ),
            explanation="No video frames were available for OpenCV fog analysis.",
        )

    avg_score = int(round(float(np.mean([r.fog_score for r in frame_results]))))
    peak_score = max(r.fog_score for r in frame_results)
    visibility_index = max(0, 100 - avg_score)
    severity, estimate = _classify_fog_severity(avg_score)

    deltas = [r.indicators.frame_delta for r in frame_results if r.indicators.frame_delta is not None]
    avg_delta = round(float(np.mean(deltas)), 2) if deltas else None

    indicators = FogIndicators(
        rms_contrast=round(float(np.mean([r.indicators.rms_contrast for r in frame_results])), 2),
        edge_sharpness=round(float(np.mean([r.indicators.edge_sharpness for r in frame_results])), 2),
        dark_channel_mean=round(float(np.mean([r.indicators.dark_channel_mean for r in frame_results])), 2),
        mean_saturation=round(float(np.mean([r.indicators.mean_saturation for r in frame_results])), 2),
        mean_luminance=round(float(np.mean([r.indicators.mean_luminance for r in frame_results])), 2),
        frame_delta=avg_delta,
    )

    score_span = peak_score - min(r.fog_score for r in frame_results)
    explanation = (
        f"Aggregated across {len(frame_results)} analyzed frames: average fog score {avg_score}/100 "
        f"(peak {peak_score}/100, frame-to-frame score variation {score_span} pts). "
        f"Mean RMS contrast={indicators.rms_contrast:.1f}, edge sharpness={indicators.edge_sharpness:.1f}, "
        f"dark-channel haze={indicators.dark_channel_mean:.1f}, saturation={indicators.mean_saturation:.1f}."
    )

    return FogAnalysisResult(
        fog_severity=severity,
        fog_score=avg_score,
        visibility_index=visibility_index,
        is_calibrated_meters=False,
        image_based_estimate=estimate,
        indicators=indicators,
        explanation=explanation,
    )


def get_last_camera_gray() -> np.ndarray | None:
    """Return the previous live camera grayscale frame for temporal frame-delta computation."""
    return _last_camera_gray


def set_last_camera_gray(gray: np.ndarray | None) -> None:
    """Store (or clear) the latest live camera grayscale frame."""
    global _last_camera_gray
    _last_camera_gray = gray


def record_latest_analysis(
    filename: str,
    result: FogAnalysisResult,
    *,
    source: str = "uploaded_media_analysis",
) -> None:
    """Persist the latest real image/video/camera fog analysis in memory for /api/visibility/analyze."""
    global _latest_analysis
    _latest_analysis = VisibilityAnalyzeResponse(
        has_analyzed_media=True,
        source=source,
        filename=filename,
        is_calibrated_meters=False,
        fog_severity=result.fog_severity,
        fog_score=result.fog_score,
        visibility_index=result.visibility_index,
        image_based_estimate=result.image_based_estimate,
        indicators=result.indicators,
        explanation=result.explanation,
        analyzed_at=datetime.now(timezone.utc).isoformat(),
    )


def get_latest_analysis() -> VisibilityAnalyzeResponse:
    """Return the latest real fog analysis, or an honest unanalyzed baseline status."""
    if _latest_analysis is not None:
        return _latest_analysis

    return VisibilityAnalyzeResponse(
        has_analyzed_media=False,
        source="no_media_analyzed",
        filename=None,
        is_calibrated_meters=False,
        fog_severity="Moderate Fog",
        fog_score=0,
        visibility_index=100,
        image_based_estimate="No uploaded image or road video has been analyzed in this session yet.",
        indicators=None,
        explanation=(
            "Upload a road video or frame via POST /api/detection/process-video or "
            "POST /api/detection/process-frame to compute OpenCV contrast, edge sharpness, "
            "dark-channel haze, and frame-delta visibility estimates."
        ),
        analyzed_at=None,
    )
