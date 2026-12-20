import {
  CarFront,
  Clock,
  CloudFog,
  Construction,
  PawPrint,
  PersonStanding,
  ShieldCheck,
  TriangleAlert,
  type LucideIcon,
} from "lucide-react";
import { blue, green, purple, red, yellow } from "../data";

export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL?.replace(/\/$/, "") || "http://localhost:8000";

export const WS_BASE_URL = API_BASE_URL.replace(/^http/, "ws") + "/ws/live";

export interface TrustFactor {
  key: string;
  label: string;
  score: number;
  weight: number;
  weighted_contribution: number;
  rationale: string;
}

export interface TrustEvaluation {
  score: number;
  status: string;
  is_calibrated_probability: boolean;
  disclaimer: string;
  factors: TrustFactor[];
  explanation: string;
}

export interface HazardReportItem {
  report_id: string;
  hazard_id: string;
  vehicle_id: string;
  category: string;
  object_class: string | null;
  confidence: number;
  location: string;
  location_status: string;
  map_x: number | null;
  map_y: number | null;
  session_id: string | null;
  tracking_id: number | null;
  report_kind: string;
  source_type: string;
  is_simulated: boolean;
  notes: string;
  reported_at: string;
}

export interface HazardAuditEventItem {
  id: number;
  hazard_id: string;
  event_type: string;
  actor_vehicle_id: string | null;
  trust_score: number;
  status_before: string | null;
  status_after: string;
  summary: string;
  is_simulated: boolean;
  created_at: string;
}

export interface BackendHazard {
  hazard_id: string;
  category: string;
  object_class: string | null;
  location: string;
  location_status: string;
  vehicle_id: string;
  corroborating_vehicles: string[];
  conflicting_vehicles: string[];
  session_id: string | null;
  tracking_id: number | null;
  source_type: string;
  age_seconds: number;
  confidence: number;
  trust_score: number;
  trust_explanation: string;
  trust_factors: TrustFactor[];
  status: string;
  risk_level: number;
  corroborating_reports: number;
  duplicate_count: number;
  conflict_count: number;
  map_x: number | null;
  map_y: number | null;
  is_simulated: boolean;
  is_calibrated_probability: boolean;
  outcome?: string | null;
  warning_issued?: boolean;
  reports?: HazardReportItem[];
  timeline?: HazardAuditEventItem[];
  expires_at?: string | null;
  created_at: string;
  updated_at: string;
}

export interface BackendVehicle {
  vehicle_id: string;
  location: string;
  speed_kmh: number;
  risk_level: number;
  online: boolean;
  notified: boolean;
  last_contact_age_seconds: number;
  map_x: number | null;
  map_y: number | null;
  heading_deg: number | null;
  is_simulated: boolean;
  telemetry_label: string;
  updated_at: string;
}

export interface BackendVisibility {
  current_visibility_meters: number;
  fog_density: string;
  road_risk: string;
  corridor: string;
  is_simulated: boolean;
  sensor_connected: boolean;
  has_analyzed_media?: boolean;
  note: string;
  trends: Record<string, { labels: string[]; values: number[] }>;
  distribution_percentages: number[];
  historical_hazard_frequency: { labels: string[]; values: number[] };
  timestamp: string;
}

export interface BackendAlert {
  alert_id: string;
  hazard_id: string;
  title: string;
  location: string;
  source_vehicle: string;
  severity: number;
  trust_score: number;
  delivery_status: string;
  reviewed: boolean;
  is_simulated: boolean;
  created_at: string;
}

export interface BackendTrustNetwork {
  featured_hazard_id: string;
  featured_category: string;
  featured_location: string;
  location_status: string;
  source_type: string;
  reporting_vehicle: string;
  corroborating_vehicle: string | null;
  corroborating_vehicles: string[];
  conflicting_vehicles: string[];
  approaching_vehicle: string | null;
  approaching_vehicles: string[];
  duplicate_count: number;
  conflict_count: number;
  evaluation: TrustEvaluation;
  reports: HazardReportItem[];
  timeline: HazardAuditEventItem[];
  evaluated_hazards_count: number;
  corroborated_hazards_count: number;
  pending_hazards_count: number;
  rejected_hazards_count: number;
  expired_hazards_count: number;
  is_simulated: boolean;
}

export interface HealthResponse {
  status: string;
  service: string;
  version: string;
  environment: string;
  database: string;
  websocket_clients: number;
  telemetry_mode: string;
  ai_vision_connected: boolean;
  aws_connected: boolean;
  timestamp: string;
}

export interface BoundingBox {
  x1: number;
  y1: number;
  x2: number;
  y2: number;
  x1_norm: number;
  y1_norm: number;
  x2_norm: number;
  y2_norm: number;
}

export interface DetectionItem {
  class_id: number;
  class_name: string;
  display_label: string;
  category: string;
  confidence: number;
  confidence_pct: number;
  track_id: number | null;
  bbox: BoundingBox;
}

export interface FogIndicators {
  rms_contrast: number;
  edge_sharpness: number;
  dark_channel_mean: number;
  mean_saturation: number;
  mean_luminance: number;
  frame_delta: number | null;
}

export interface FogAnalysisResult {
  fog_severity: string;
  fog_score: number;
  visibility_index: number;
  is_calibrated_meters: boolean;
  image_based_estimate: string;
  indicators: FogIndicators;
  explanation: string;
}

export interface AnnotatedFrameItem {
  frame_index: number;
  timestamp_sec: number;
  image_base64: string;
  detections: DetectionItem[];
  fog: FogAnalysisResult;
}

export interface ClassSummaryItem {
  class_name: string;
  display_label: string;
  category: string;
  total_detections: number;
  unique_tracks: number;
  max_confidence: number;
  avg_confidence: number;
}

export interface FrameAnalysisResponse {
  session_id: string;
  filename: string;
  width: number;
  height: number;
  model_name: string;
  device: string;
  inference_time_ms: number;
  total_detections: number;
  detections: DetectionItem[];
  fog: FogAnalysisResult;
  annotated_image_base64: string;
  created_hazards: BackendHazard[];
  is_real_inference: boolean;
}

export interface VideoProcessingResponse {
  session_id: string;
  filename: string;
  file_size_bytes: number;
  width: number;
  height: number;
  fps: number;
  total_frames: number;
  duration_sec: number;
  frames_processed: number;
  frame_stride: number;
  tracking_enabled: boolean;
  model_name: string;
  device: string;
  total_inference_time_ms: number;
  avg_frame_inference_ms: number;
  total_detections: number;
  unique_tracked_objects: number;
  class_summaries: ClassSummaryItem[];
  overall_fog: FogAnalysisResult;
  annotated_frames: AnnotatedFrameItem[];
  created_hazards: BackendHazard[];
  is_real_inference: boolean;
  limitations: string[];
}

export interface DetectionStatusResponse {
  ready: boolean;
  model_name: string;
  model_loaded: boolean;
  device: string;
  gpu_available: boolean;
  tracking_supported: boolean;
  supported_road_classes: Record<string, string>;
  supported_animal_classes: Record<string, string>;
  unsupported_class_note: string;
  max_video_size_mb: number;
  allowed_video_extensions: string[];
  allowed_image_extensions: string[];
}

export interface VisibilityAnalyzeResponse {
  has_analyzed_media: boolean;
  source: string;
  filename: string | null;
  is_calibrated_meters: boolean;
  fog_severity: string;
  fog_score: number;
  visibility_index: number;
  image_based_estimate: string;
  indicators: FogIndicators | null;
  explanation: string;
  analyzed_at: string | null;
}

export interface UiHazardEvent {
  id: string;
  name: string;
  objectClass?: string | null;
  icon: LucideIcon;
  color: string;
  location: string;
  locationStatus?: string;
  age: number;
  trust: number;
  confidence: number;
  status: string;
  risk: number;
  x: number | null;
  y: number | null;
  vehicle: string;
  corroboratingVehicles?: string[];
  conflictingVehicles?: string[];
  sessionId?: string | null;
  trackingId?: number | null;
  sourceType?: string;
  corroboratingReports?: number;
  duplicateCount?: number;
  conflictCount?: number;
  trustExplanation?: string;
  trustFactors?: TrustFactor[];
  reports?: HazardReportItem[];
  timeline?: HazardAuditEventItem[];
  warningIssued?: boolean;
  isSimulated?: boolean;
}

export interface UiFleetVehicle {
  id: string;
  location: string;
  speed: number;
  risk: number;
  online: boolean;
  notified: boolean;
  age: number;
  mapX?: number | null;
  mapY?: number | null;
  headingDeg?: number | null;
  isSimulated?: boolean;
}

function resolveCategoryVisual(category: string, riskLevel: number): { icon: LucideIcon; color: string } {
  const lower = category.toLowerCase();
  if (lower.includes("animal") || lower.includes("deer") || lower.includes("dog") || lower.includes("bird")) {
    return { icon: PawPrint, color: yellow };
  }
  if (lower.includes("vehicle") || lower.includes("stopped") || lower.includes("car") || lower.includes("truck") || lower.includes("bus")) {
    return { icon: CarFront, color: red };
  }
  if (lower.includes("fog")) return { icon: CloudFog, color: purple };
  if (lower.includes("pedestrian") || lower.includes("person")) return { icon: PersonStanding, color: yellow };
  if (lower.includes("collision")) return { icon: TriangleAlert, color: red };
  if (lower.includes("verified")) return { icon: ShieldCheck, color: green };
  if (lower.includes("expired")) return { icon: Clock, color: blue };
  if (lower.includes("obstruction")) return { icon: Construction, color: red };
  return {
    icon: TriangleAlert,
    color: riskLevel >= 3 ? red : riskLevel === 2 ? yellow : riskLevel === 1 ? blue : green,
  };
}

export function mapBackendHazardToUiEvent(h: BackendHazard): UiHazardEvent {
  const { icon, color } = resolveCategoryVisual(h.category, h.risk_level);
  return {
    id: h.hazard_id,
    name: h.category,
    objectClass: h.object_class,
    icon,
    color,
    location: h.location,
    locationStatus: h.location_status,
    age: h.age_seconds,
    trust: h.trust_score,
    confidence: h.confidence,
    status: h.status,
    risk: h.risk_level,
    x: h.map_x,
    y: h.map_y,
    vehicle: h.vehicle_id,
    corroboratingVehicles: h.corroborating_vehicles ?? [],
    conflictingVehicles: h.conflicting_vehicles ?? [],
    sessionId: h.session_id,
    trackingId: h.tracking_id,
    sourceType: h.source_type,
    corroboratingReports: h.corroborating_reports,
    duplicateCount: h.duplicate_count ?? 0,
    conflictCount: h.conflict_count ?? 0,
    trustExplanation: h.trust_explanation,
    trustFactors: h.trust_factors,
    reports: h.reports ?? [],
    timeline: h.timeline ?? [],
    warningIssued: Boolean(h.warning_issued),
    isSimulated: h.is_simulated,
  };
}

export function mapBackendVehicleToUiFleet(v: BackendVehicle): UiFleetVehicle {
  return {
    id: v.vehicle_id,
    location: v.location,
    speed: v.speed_kmh,
    risk: v.risk_level,
    online: v.online,
    notified: v.notified,
    age: v.last_contact_age_seconds,
    mapX: v.map_x,
    mapY: v.map_y,
    headingDeg: v.heading_deg,
    isSimulated: v.is_simulated,
  };
}

async function fetchJson<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    signal: init?.signal ?? AbortSignal.timeout(4000),
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
  });
  if (!res.ok) {
    let detail = `API ${path} failed with ${res.status}`;
    try {
      const body = (await res.json()) as { detail?: string };
      if (body.detail) detail = body.detail;
    } catch {
      // ignore parse failure
    }
    throw new Error(detail);
  }
  return (await res.json()) as T;
}

export interface ProcessFrameOptions {
  confidence?: number;
  enableTracking?: boolean;
  resetTracker?: boolean;
  persistMedia?: boolean;
  includeAnnotated?: boolean;
  vehicleId?: string;
  location?: string;
  locationStatus?: "provided" | "simulated" | "missing";
  mapX?: number;
  mapY?: number;
  createHazards?: boolean;
  signal?: AbortSignal;
}

export interface ProcessVideoOptions {
  vehicleId?: string;
  location?: string;
  locationStatus?: "provided" | "simulated" | "missing";
  mapX?: number;
  mapY?: number;
  createHazards?: boolean;
}

export const fogGuardApi = {
  health: () => fetchJson<HealthResponse>("/api/health"),
  hazards: () => fetchJson<BackendHazard[]>("/api/hazards"),
  hazard: (hazardId: string) => fetchJson<BackendHazard>(`/api/hazards/${encodeURIComponent(hazardId)}`),
  vehicles: () => fetchJson<BackendVehicle[]>("/api/vehicles"),
  visibility: () => fetchJson<BackendVisibility>("/api/visibility"),
  visibilityAnalyze: () => fetchJson<VisibilityAnalyzeResponse>("/api/visibility/analyze"),
  detectionStatus: () => fetchJson<DetectionStatusResponse>("/api/detection/status"),
  alerts: () => fetchJson<BackendAlert[]>("/api/alerts"),
  trustNetwork: (hazardId?: string) =>
    fetchJson<BackendTrustNetwork>(
      hazardId ? `/api/trust-network?hazard_id=${encodeURIComponent(hazardId)}` : "/api/trust-network",
    ),
  corroborateHazard: (
    hazardId: string,
    payload: {
      vehicle_id: string;
      confidence?: number;
      action?: "corroborate" | "conflict" | "clear";
      category?: string;
      location?: string;
      location_status?: "provided" | "simulated" | "missing";
      notes?: string;
      is_simulated?: boolean;
    },
  ) =>
    fetchJson<BackendHazard>(`/api/hazards/${encodeURIComponent(hazardId)}/corroborate`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  expireStaleHazards: (payload: { hazard_id?: string; ttl_seconds?: number; force_expire?: boolean }) =>
    fetchJson<{ expired_count: number; expired_hazard_ids: string[]; hazards: BackendHazard[] }>(
      "/api/hazards/expire-stale",
      {
        method: "POST",
        body: JSON.stringify(payload),
      },
    ),
  updateAlertReview: (hazardId: string, reviewed: boolean) =>
    fetchJson<{ alert_id: string; hazard_id: string; reviewed: boolean }>(
      `/api/alerts/${encodeURIComponent(hazardId)}/review`,
      {
        method: "PATCH",
        body: JSON.stringify({ reviewed }),
      },
    ),
  processFrame: async (blob: Blob, options?: ProcessFrameOptions): Promise<FrameAnalysisResponse> => {
    const form = new FormData();
    const filename = blob instanceof File ? blob.name : "camera-frame.jpg";
    form.append("file", blob, filename);
    const params = new URLSearchParams();
    if (options?.confidence !== undefined) params.set("confidence", String(options.confidence));
    if (options?.enableTracking !== undefined) params.set("enable_tracking", String(options.enableTracking));
    if (options?.resetTracker !== undefined) params.set("reset_tracker", String(options.resetTracker));
    if (options?.persistMedia !== undefined) params.set("persist_media", String(options.persistMedia));
    if (options?.includeAnnotated !== undefined) params.set("include_annotated", String(options.includeAnnotated));
    if (options?.vehicleId) params.set("vehicle_id", options.vehicleId);
    if (options?.location) params.set("location", options.location);
    if (options?.locationStatus) params.set("location_status", options.locationStatus);
    if (options?.mapX !== undefined) params.set("map_x", String(options.mapX));
    if (options?.mapY !== undefined) params.set("map_y", String(options.mapY));
    if (options?.createHazards !== undefined) params.set("create_hazards", String(options.createHazards));
    const qs = params.toString();
    const res = await fetch(`${API_BASE_URL}/api/detection/process-frame${qs ? `?${qs}` : ""}`, {
      method: "POST",
      body: form,
      signal: options?.signal ?? AbortSignal.timeout(15000),
    });
    if (!res.ok) {
      let detail = `Frame detection failed (${res.status})`;
      try {
        const body = (await res.json()) as { detail?: string };
        if (body.detail) detail = body.detail;
      } catch {
        // ignore JSON parse error
      }
      throw new Error(detail);
    }
    return (await res.json()) as FrameAnalysisResponse;
  },
  processVideo: async (file: File, options?: ProcessVideoOptions): Promise<VideoProcessingResponse> => {
    const form = new FormData();
    form.append("file", file);
    const params = new URLSearchParams();
    if (options?.vehicleId) params.set("vehicle_id", options.vehicleId);
    if (options?.location) params.set("location", options.location);
    if (options?.locationStatus) params.set("location_status", options.locationStatus);
    if (options?.mapX !== undefined) params.set("map_x", String(options.mapX));
    if (options?.mapY !== undefined) params.set("map_y", String(options.mapY));
    if (options?.createHazards !== undefined) params.set("create_hazards", String(options.createHazards));
    const qs = params.toString();
    const res = await fetch(`${API_BASE_URL}/api/detection/process-video${qs ? `?${qs}` : ""}`, {
      method: "POST",
      body: form,
      signal: AbortSignal.timeout(180000),
    });
    if (!res.ok) {
      let detail = `Video processing failed (${res.status})`;
      try {
        const body = (await res.json()) as { detail?: string };
        if (body.detail) detail = body.detail;
      } catch {
        // ignore JSON parse error
      }
      throw new Error(detail);
    }
    return (await res.json()) as VideoProcessingResponse;
  },
};
