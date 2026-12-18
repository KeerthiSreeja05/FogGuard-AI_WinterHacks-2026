"""Database, collaborative reporting, detection-to-hazard pipeline, and lifecycle services."""

import json
import re
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.alert import Alert
from app.models.hazard import Hazard, HazardAuditEvent, HazardReport
from app.models.vehicle import Vehicle
from app.schemas.hazard import (
    HazardAuditEventItem,
    HazardCorroborateRequest,
    HazardCreate,
    HazardReportItem,
    HazardResponse,
    TrustFactor,
    TrustNetworkResponse,
)
from app.services.trust_engine import EXPIRY_SECONDS, evaluate_hazard_trust

SEED_HAZARDS = [
    ("HZ-1048", "Animal detected", None, "I-84 East, Lloyd District", "FG-101", 12, 98, 2, 2, 65.0, 41.0),
    ("HZ-1047", "Vehicle stopped", "car", "I-405 North, Pearl District", "FG-102", 45, 95, 3, 2, 28.0, 35.0),
    ("HZ-1046", "Dense fog ahead", None, "I-5 South, South Waterfront", "FG-103", 128, 97, 2, 2, 55.0, 75.0),
    ("HZ-1045", "Pedestrian detected", "person", "SE Belmont St", "FG-104", 246, 84, 1, 0, 80.0, 63.0),
    ("HZ-1044", "High collision risk", None, "US-26, Sunset Hwy", "FG-105", 325, 93, 3, 1, 17.0, 64.0),
    ("HZ-1043", "Road obstruction", None, "NE Broadway", "FG-106", 484, 98, 0, 2, 53.0, 23.0),
    ("HZ-1042", "Hazard expired", None, "SW Market St", "FG-107", 920, 75, 0, 0, 32.0, 80.0),
    ("HZ-1041", "Road obstruction", None, "I-84, Hollywood", "FG-108", 640, 81, 2, 0, 89.0, 24.0),
]

SEED_WITNESSES = ["FG-105", "FG-109", "FG-112", "FG-114"]


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _ensure_aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def _new_report_id() -> str:
    return f"RPT-{uuid.uuid4().hex[:8].upper()}"


def _corridor_token(location: str | None) -> str:
    if not location:
        return ""
    return location.split(",")[0].strip().lower()


def _infer_risk_level(object_class: str) -> int:
    lower = object_class.lower()
    if lower in {"person", "bicycle", "motorcycle"}:
        return 3
    if lower in {"car", "truck", "bus", "train", "dog", "horse", "cow", "bear", "sheep"}:
        return 2
    return 1


def _category_from_object_class(object_class: str, display_label: str) -> str:
    lower = object_class.lower()
    if lower == "person":
        return "Pedestrian detected"
    if lower in {"bird", "cat", "dog", "horse", "sheep", "cow", "elephant", "bear", "zebra", "giraffe"}:
        return f"Animal detected ({display_label})"
    return f"{display_label} hazard detected"


def _normalize_location(
    location: str | None,
    location_status: str | None,
    map_x: float | None,
    map_y: float | None,
) -> tuple[str, str, float | None, float | None]:
    cleaned = (location or "").strip()
    if not cleaned or location_status == "missing" or cleaned.lower() in {"missing", "unknown", "none", "n/a"}:
        return "Location not provided", "missing", None, None

    status = location_status or "simulated"
    if map_x is not None and map_y is not None:
        if not (0.0 <= map_x <= 100.0 and 0.0 <= map_y <= 100.0):
            return cleaned, "missing", map_x, map_y
    return cleaned, status, map_x, map_y


def _get_reports_and_timeline(
    db: Session, hazard_id: str
) -> tuple[list[HazardReportItem], list[HazardAuditEventItem]]:
    reports = db.scalars(
        select(HazardReport)
        .where(HazardReport.hazard_id == hazard_id)
        .order_by(HazardReport.reported_at.asc(), HazardReport.id.asc())
    ).all()
    events = db.scalars(
        select(HazardAuditEvent)
        .where(HazardAuditEvent.hazard_id == hazard_id)
        .order_by(HazardAuditEvent.created_at.asc(), HazardAuditEvent.id.asc())
    ).all()
    return (
        [HazardReportItem.model_validate(r) for r in reports],
        [HazardAuditEventItem.model_validate(e) for e in events],
    )


def _to_hazard_response(
    db: Session,
    row: Hazard,
    *,
    outcome: str | None = None,
    warning_issued: bool = False,
) -> HazardResponse:
    raw_factors = json.loads(row.trust_factors_json or "[]")
    factors = [TrustFactor.model_validate(item) for item in raw_factors]
    reports, timeline = _get_reports_and_timeline(db, row.hazard_id)

    corroborating_vehicles = sorted(
        {r.vehicle_id for r in reports if r.report_kind == "corroboration" and r.vehicle_id != row.vehicle_id}
    )
    conflicting_vehicles = sorted(
        {r.vehicle_id for r in reports if r.report_kind == "conflict"}
    )

    return HazardResponse(
        hazard_id=row.hazard_id,
        category=row.category,
        object_class=row.object_class,
        location=row.location,
        location_status=row.location_status,
        vehicle_id=row.vehicle_id,
        corroborating_vehicles=corroborating_vehicles,
        conflicting_vehicles=conflicting_vehicles,
        session_id=row.session_id,
        tracking_id=row.tracking_id,
        source_type=row.source_type,
        age_seconds=row.age_seconds,
        confidence=row.confidence,
        trust_score=row.trust_score,
        trust_explanation=row.trust_explanation,
        trust_factors=factors,
        status=row.status,
        risk_level=row.risk_level,
        corroborating_reports=row.corroborating_reports,
        duplicate_count=row.duplicate_count,
        conflict_count=row.conflict_count,
        map_x=row.map_x,
        map_y=row.map_y,
        is_simulated=row.is_simulated,
        is_calibrated_probability=False,
        outcome=outcome,
        warning_issued=warning_issued or (row.status == "Corroborated" and row.trust_score >= 70),
        reports=reports,
        timeline=timeline,
        expires_at=row.expires_at,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def _next_hazard_id(db: Session) -> str:
    ids = db.scalars(select(Hazard.hazard_id)).all()
    max_num = 1048
    for hid in ids:
        match = re.search(r"(\d+)$", hid)
        if match:
            max_num = max(max_num, int(match.group(1)))
    return f"HZ-{max_num + 1}"


def _sync_alert_for_hazard(db: Session, hazard: Hazard) -> str:
    alert_id = f"AL-{hazard.hazard_id.replace('HZ-', '')}"
    if hazard.status == "Expired":
        delivery_status = "Expired"
    elif hazard.status == "Rejected":
        delivery_status = "Suppressed (Rejected)"
    elif hazard.status == "Corroborated" and hazard.trust_score >= 70 and hazard.location_status != "missing":
        delivery_status = "Delivered"
    else:
        delivery_status = "Pending corroboration"

    existing = db.scalar(select(Alert).where(Alert.hazard_id == hazard.hazard_id))
    if existing is None:
        db.add(
            Alert(
                alert_id=alert_id,
                hazard_id=hazard.hazard_id,
                title=hazard.category,
                location=hazard.location,
                source_vehicle=hazard.vehicle_id,
                severity=hazard.risk_level,
                trust_score=hazard.trust_score,
                delivery_status=delivery_status,
                reviewed=False,
                is_simulated=hazard.is_simulated,
            )
        )
    else:
        existing.title = hazard.category
        existing.location = hazard.location
        existing.severity = hazard.risk_level
        existing.trust_score = hazard.trust_score
        existing.delivery_status = delivery_status
    return delivery_status


def _add_audit_event(
    db: Session,
    *,
    hazard_id: str,
    event_type: str,
    actor_vehicle_id: str | None,
    trust_score: int,
    status_before: str | None,
    status_after: str,
    summary: str,
    is_simulated: bool,
    details: dict | None = None,
) -> HazardAuditEvent:
    entry = HazardAuditEvent(
        hazard_id=hazard_id,
        event_type=event_type,
        actor_vehicle_id=actor_vehicle_id,
        trust_score=trust_score,
        status_before=status_before,
        status_after=status_after,
        summary=summary,
        details_json=json.dumps(details or {}),
        is_simulated=is_simulated,
        created_at=_utcnow(),
    )
    db.add(entry)
    return entry


def _recompute_hazard_trust(db: Session, hazard: Hazard) -> tuple[str | None, str, int]:
    """Re-evaluate a hazard using all persisted reports and update its score/status."""
    status_before = hazard.status
    reports = db.scalars(
        select(HazardReport).where(HazardReport.hazard_id == hazard.hazard_id)
    ).all()

    corroborators = {
        r.vehicle_id for r in reports if r.report_kind == "corroboration" and r.vehicle_id != hazard.vehicle_id
    }
    conflicts = [r for r in reports if r.report_kind == "conflict"]
    duplicates = [r for r in reports if r.report_kind == "duplicate"]

    # Keep seeded corroboration count if no explicit report rows exist yet
    corroborating_count = len(corroborators) if reports else hazard.corroborating_reports
    hazard.corroborating_reports = corroborating_count
    hazard.conflict_count = len(conflicts)
    hazard.duplicate_count = len(duplicates)

    vehicle = db.scalar(select(Vehicle).where(Vehicle.vehicle_id == hazard.vehicle_id))
    evaluation = evaluate_hazard_trust(
        confidence=hazard.confidence,
        age_seconds=hazard.age_seconds,
        vehicle_id=hazard.vehicle_id,
        location=hazard.location,
        location_status=hazard.location_status,
        map_x=hazard.map_x,
        map_y=hazard.map_y,
        corroborating_reports=corroborating_count,
        duplicate_count=hazard.duplicate_count,
        conflict_count=hazard.conflict_count,
        vehicle_known=vehicle is not None,
        vehicle_online=vehicle.online if vehicle else None,
        vehicle_location=vehicle.location if vehicle else None,
    )

    hazard.trust_score = evaluation.score
    hazard.trust_explanation = evaluation.explanation
    hazard.trust_factors_json = json.dumps([f.model_dump() for f in evaluation.factors])
    hazard.status = evaluation.status
    hazard.updated_at = _utcnow()
    _sync_alert_for_hazard(db, hazard)
    return status_before, evaluation.status, evaluation.score


def seed_hazards_if_empty(db: Session) -> None:
    """Populate initial simulated hazard baseline and backfill Phase 3 audit/report rows."""
    existing_hazards = db.scalars(select(Hazard)).all()
    vehicles_by_id = {v.vehicle_id: v for v in db.scalars(select(Vehicle)).all()}

    if not existing_hazards:
        now = _utcnow()
        for (
            hazard_id,
            category,
            object_class,
            location,
            vehicle_id,
            age_seconds,
            confidence,
            risk_level,
            corroborating_reports,
            map_x,
            map_y,
        ) in SEED_HAZARDS:
            vehicle = vehicles_by_id.get(vehicle_id)
            evaluation = evaluate_hazard_trust(
                confidence=confidence,
                age_seconds=age_seconds,
                vehicle_id=vehicle_id,
                location=location,
                location_status="simulated",
                map_x=map_x,
                map_y=map_y,
                corroborating_reports=corroborating_reports,
                vehicle_known=vehicle is not None,
                vehicle_online=vehicle.online if vehicle else None,
                vehicle_location=vehicle.location if vehicle else None,
            )
            hazard = Hazard(
                hazard_id=hazard_id,
                category=category,
                object_class=object_class,
                location=location,
                location_status="simulated",
                vehicle_id=vehicle_id,
                source_type="simulated_vehicle",
                age_seconds=age_seconds,
                confidence=confidence,
                trust_score=evaluation.score,
                trust_explanation=evaluation.explanation,
                trust_factors_json=json.dumps([f.model_dump() for f in evaluation.factors]),
                status=evaluation.status,
                risk_level=risk_level,
                corroborating_reports=corroborating_reports,
                duplicate_count=0,
                conflict_count=0,
                map_x=map_x,
                map_y=map_y,
                is_simulated=True,
                expires_at=now + timedelta(seconds=max(0, EXPIRY_SECONDS - age_seconds)),
            )
            db.add(hazard)
            db.flush()

            # Primary simulated vehicle report
            db.add(
                HazardReport(
                    report_id=_new_report_id(),
                    hazard_id=hazard.hazard_id,
                    vehicle_id=vehicle_id,
                    category=category,
                    object_class=object_class,
                    confidence=confidence,
                    location=location,
                    location_status="simulated",
                    map_x=map_x,
                    map_y=map_y,
                    report_kind="primary",
                    source_type="simulated_vehicle",
                    is_simulated=True,
                    notes="Initial simulated fleet observation",
                    reported_at=now - timedelta(seconds=age_seconds),
                )
            )
            _add_audit_event(
                db,
                hazard_id=hazard.hazard_id,
                event_type="hazard_report_received",
                actor_vehicle_id=vehicle_id,
                trust_score=evaluation.score,
                status_before=None,
                status_after="Pending" if corroborating_reports > 0 else evaluation.status,
                summary=f"{vehicle_id} reported {category} on {location} (simulated telemetry)",
                is_simulated=True,
            )

            for idx in range(corroborating_reports):
                witness_id = [w for w in SEED_WITNESSES if w != vehicle_id][idx % 3]
                db.add(
                    HazardReport(
                        report_id=_new_report_id(),
                        hazard_id=hazard.hazard_id,
                        vehicle_id=witness_id,
                        category=category,
                        object_class=object_class,
                        confidence=max(75, confidence - 4),
                        location=location,
                        location_status="simulated",
                        map_x=map_x,
                        map_y=map_y,
                        report_kind="corroboration",
                        source_type="simulated_vehicle",
                        is_simulated=True,
                        notes="Independent simulated corroborating vehicle observation",
                        reported_at=now - timedelta(seconds=max(0, age_seconds - 5)),
                    )
                )
                _add_audit_event(
                    db,
                    hazard_id=hazard.hazard_id,
                    event_type="hazard_corroborated",
                    actor_vehicle_id=witness_id,
                    trust_score=evaluation.score,
                    status_before="Pending",
                    status_after=evaluation.status,
                    summary=f"{witness_id} independently corroborated {category} on {location}",
                    is_simulated=True,
                )

            if evaluation.status == "Corroborated" and evaluation.score >= 70:
                _add_audit_event(
                    db,
                    hazard_id=hazard.hazard_id,
                    event_type="hazard_warning",
                    actor_vehicle_id="TrustEngine",
                    trust_score=evaluation.score,
                    status_before="Pending",
                    status_after="Corroborated",
                    summary=f"Verified warning issued to approaching simulated vehicles for {hazard.hazard_id}",
                    is_simulated=True,
                )
            elif evaluation.status == "Expired":
                _add_audit_event(
                    db,
                    hazard_id=hazard.hazard_id,
                    event_type="hazard_expired",
                    actor_vehicle_id="LifecycleMonitor",
                    trust_score=0,
                    status_before="Pending",
                    status_after="Expired",
                    summary=f"{hazard.hazard_id} expired after {EXPIRY_SECONDS}s without fresh confirmation",
                    is_simulated=True,
                )

            _sync_alert_for_hazard(db, hazard)

        db.commit()
        return

    # Upgrade existing Phase 1 rows cleanly if hazard_reports is still empty
    existing_reports = db.scalar(select(HazardReport.id).limit(1))
    if existing_reports is None:
        now = _utcnow()
        for h in existing_hazards:
            vehicle = vehicles_by_id.get(h.vehicle_id)
            evaluation = evaluate_hazard_trust(
                confidence=h.confidence,
                age_seconds=h.age_seconds,
                vehicle_id=h.vehicle_id,
                location=h.location,
                location_status=h.location_status or "simulated",
                map_x=h.map_x,
                map_y=h.map_y,
                corroborating_reports=h.corroborating_reports,
                vehicle_known=vehicle is not None,
                vehicle_online=vehicle.online if vehicle else None,
                vehicle_location=vehicle.location if vehicle else None,
            )
            h.trust_score = evaluation.score
            h.trust_explanation = evaluation.explanation
            h.trust_factors_json = json.dumps([f.model_dump() for f in evaluation.factors])
            h.status = evaluation.status
            if h.expires_at is None:
                h.expires_at = now + timedelta(seconds=max(0, EXPIRY_SECONDS - h.age_seconds))

            db.add(
                HazardReport(
                    report_id=_new_report_id(),
                    hazard_id=h.hazard_id,
                    vehicle_id=h.vehicle_id,
                    category=h.category,
                    object_class=h.object_class,
                    confidence=h.confidence,
                    location=h.location,
                    location_status=h.location_status or "simulated",
                    map_x=h.map_x,
                    map_y=h.map_y,
                    report_kind="primary",
                    source_type=h.source_type or "simulated_vehicle",
                    is_simulated=h.is_simulated,
                    notes="Backfilled baseline observation",
                    reported_at=now - timedelta(seconds=h.age_seconds),
                )
            )
            for idx in range(h.corroborating_reports):
                witness_id = [w for w in SEED_WITNESSES if w != h.vehicle_id][idx % 3]
                db.add(
                    HazardReport(
                        report_id=_new_report_id(),
                        hazard_id=h.hazard_id,
                        vehicle_id=witness_id,
                        category=h.category,
                        object_class=h.object_class,
                        confidence=max(75, h.confidence - 4),
                        location=h.location,
                        location_status=h.location_status or "simulated",
                        map_x=h.map_x,
                        map_y=h.map_y,
                        report_kind="corroboration",
                        source_type="simulated_vehicle",
                        is_simulated=True,
                        notes="Backfilled simulated witness observation",
                        reported_at=now - timedelta(seconds=max(0, h.age_seconds - 5)),
                    )
                )
            _add_audit_event(
                db,
                hazard_id=h.hazard_id,
                event_type="hazard_corroborated" if evaluation.status == "Corroborated" else "hazard_report_received",
                actor_vehicle_id=h.vehicle_id,
                trust_score=evaluation.score,
                status_before=None,
                status_after=evaluation.status,
                summary=f"Synchronized baseline hazard {h.hazard_id} ({evaluation.status})",
                is_simulated=h.is_simulated,
            )
            _sync_alert_for_hazard(db, h)
        db.commit()


def list_hazards(
    db: Session,
    *,
    status: str | None = None,
    risk_level: int | None = None,
    limit: int | None = None,
) -> list[HazardResponse]:
    """List hazard reports ordered newest-first."""
    stmt = select(Hazard).order_by(Hazard.id.desc())
    if status:
        stmt = stmt.where(Hazard.status.ilike(status))
    if risk_level is not None:
        stmt = stmt.where(Hazard.risk_level == risk_level)
    if limit is not None:
        stmt = stmt.limit(limit)

    rows = db.scalars(stmt).all()
    rows_sorted = sorted(
        rows,
        key=lambda r: int(re.search(r"(\d+)$", r.hazard_id).group(1)) if re.search(r"(\d+)$", r.hazard_id) else r.id,
        reverse=True,
    )
    return [_to_hazard_response(db, row) for row in rows_sorted]


def get_hazard_by_id(db: Session, hazard_id: str) -> HazardResponse | None:
    """Retrieve a single hazard report, its reports, and its audit timeline."""
    row = db.scalar(select(Hazard).where(Hazard.hazard_id == hazard_id))
    return _to_hazard_response(db, row) if row else None


def _find_matching_active_hazard(
    db: Session,
    *,
    category: str,
    location: str,
    location_status: str,
    object_class: str | None,
    session_id: str | None = None,
    tracking_id: int | None = None,
) -> Hazard | None:
    if location_status == "missing":
        return None
    corridor = _corridor_token(location)
    if not corridor:
        return None

    candidates = db.scalars(
        select(Hazard)
        .where(Hazard.status.in_(["Pending", "Corroborated"]))
        .order_by(Hazard.id.desc())
    ).all()
    for candidate in candidates:
        if (
            session_id is not None
            and candidate.session_id == session_id
            and tracking_id is not None
            and candidate.tracking_id is not None
            and candidate.tracking_id != tracking_id
        ):
            continue
        if _corridor_token(candidate.location) != corridor:
            continue
        if candidate.category.lower() == category.lower():
            return candidate
        if object_class and candidate.object_class and candidate.object_class.lower() == object_class.lower():
            return candidate
    return None


def submit_hazard_report(
    db: Session,
    payload: HazardCreate,
) -> tuple[HazardResponse, list[tuple[str, dict]]]:
    """Process a primary, duplicate, corroborating, or conflicting hazard report.

    Returns (HazardResponse, list of (ws_event_name, payload_dict) to broadcast).
    """
    now = _utcnow()
    ws_events: list[tuple[str, dict]] = []
    norm_loc, norm_loc_status, norm_x, norm_y = _normalize_location(
        payload.location, payload.location_status, payload.map_x, payload.map_y
    )

    # 1. Determine if this targets an existing hazard (explicit hazard_id or active corridor match)
    target: Hazard | None = None
    if payload.hazard_id:
        target = db.scalar(select(Hazard).where(Hazard.hazard_id == payload.hazard_id.strip()))
        if target is None and payload.report_action in ("corroborate", "conflict", "clear"):
            raise KeyError(f"Hazard '{payload.hazard_id}' not found")
    elif payload.report_action in ("corroborate", "conflict", "clear") or norm_loc_status != "missing":
        target = _find_matching_active_hazard(
            db,
            category=payload.category,
            location=norm_loc,
            location_status=norm_loc_status,
            object_class=payload.object_class,
            session_id=payload.session_id,
            tracking_id=payload.tracking_id,
        )

    # 2. If targeting an existing active hazard, handle duplicate / conflict / corroboration
    if target is not None and target.status != "Expired":
        # Check duplicate: same vehicle + same hazard or same session+tracking_id
        same_vehicle_report = db.scalar(
            select(HazardReport).where(
                HazardReport.hazard_id == target.hazard_id,
                HazardReport.vehicle_id == payload.vehicle_id,
                HazardReport.report_kind.in_(["primary", "corroboration"]),
            )
        )
        same_track_report = (
            payload.session_id is not None
            and payload.tracking_id is not None
            and target.session_id == payload.session_id
            and target.tracking_id == payload.tracking_id
        )

        is_conflict = payload.report_action in ("conflict", "clear") or (
            payload.category.lower() in {"all clear", "no hazard", "false positive"}
        ) or (
            payload.object_class
            and target.object_class
            and payload.object_class.lower() != target.object_class.lower()
            and payload.vehicle_id != target.vehicle_id
            and payload.report_action != "corroborate"
        )

        if same_vehicle_report is not None or same_track_report:
            if is_conflict and payload.vehicle_id != target.vehicle_id:
                pass
            else:
                db.add(
                    HazardReport(
                        report_id=_new_report_id(),
                        hazard_id=target.hazard_id,
                        vehicle_id=payload.vehicle_id,
                        category=payload.category,
                        object_class=payload.object_class,
                        confidence=payload.confidence,
                        location=norm_loc,
                        location_status=norm_loc_status,
                        map_x=norm_x,
                        map_y=norm_y,
                        session_id=payload.session_id,
                        tracking_id=payload.tracking_id,
                        report_kind="duplicate",
                        source_type=payload.source_type,
                        is_simulated=payload.is_simulated,
                        notes=payload.notes or "Duplicate observation deduplicated by trust engine",
                        reported_at=now,
                    )
                )
                db.flush()
                status_before, status_after, new_score = _recompute_hazard_trust(db, target)
                _add_audit_event(
                    db,
                    hazard_id=target.hazard_id,
                    event_type="hazard_duplicate_ignored",
                    actor_vehicle_id=payload.vehicle_id,
                    trust_score=new_score,
                    status_before=status_before,
                    status_after=status_after,
                    summary=(
                        f"Duplicate report from {payload.vehicle_id} for {target.hazard_id} deduplicated "
                        "(corroboration count unchanged)"
                    ),
                    is_simulated=payload.is_simulated,
                )
                db.commit()
                db.refresh(target)
                resp = _to_hazard_response(db, target, outcome="duplicate")
                ws_events.append(("hazard_report_received", resp.model_dump(mode="json")))
                return resp, ws_events

        if is_conflict:
            db.add(
                HazardReport(
                    report_id=_new_report_id(),
                    hazard_id=target.hazard_id,
                    vehicle_id=payload.vehicle_id,
                    category=payload.category,
                    object_class=payload.object_class,
                    confidence=payload.confidence,
                    location=norm_loc,
                    location_status=norm_loc_status,
                    map_x=norm_x,
                    map_y=norm_y,
                    session_id=payload.session_id,
                    tracking_id=payload.tracking_id,
                    report_kind="conflict",
                    source_type=payload.source_type,
                    is_simulated=payload.is_simulated,
                    notes=payload.notes or f"Conflicting observation: {payload.category}",
                    reported_at=now,
                )
            )
            db.flush()
            status_before, status_after, new_score = _recompute_hazard_trust(db, target)
            _add_audit_event(
                db,
                hazard_id=target.hazard_id,
                event_type="hazard_rejected" if status_after == "Rejected" else "hazard_conflict_flagged",
                actor_vehicle_id=payload.vehicle_id,
                trust_score=new_score,
                status_before=status_before,
                status_after=status_after,
                summary=(
                    f"{payload.vehicle_id} submitted conflicting report ({payload.category}); "
                    f"trust score adjusted to {new_score}/100 ({status_after})"
                ),
                is_simulated=payload.is_simulated,
            )
            db.commit()
            db.refresh(target)
            resp = _to_hazard_response(db, target, outcome="conflict")
            ws_events.append(("hazard_report_received", resp.model_dump(mode="json")))
            return resp, ws_events

        # Independent corroboration by a distinct vehicle
        db.add(
            HazardReport(
                report_id=_new_report_id(),
                hazard_id=target.hazard_id,
                vehicle_id=payload.vehicle_id,
                category=payload.category,
                object_class=payload.object_class or target.object_class,
                confidence=payload.confidence,
                location=norm_loc if norm_loc_status != "missing" else target.location,
                location_status=norm_loc_status if norm_loc_status != "missing" else target.location_status,
                map_x=norm_x if norm_x is not None else target.map_x,
                map_y=norm_y if norm_y is not None else target.map_y,
                session_id=payload.session_id,
                tracking_id=payload.tracking_id,
                report_kind="corroboration",
                source_type=payload.source_type,
                is_simulated=payload.is_simulated,
                notes=payload.notes or "Independent vehicle corroboration",
                reported_at=now,
            )
        )
        # Keep fresher age when newly corroborated
        target.age_seconds = min(target.age_seconds, payload.age_seconds)
        target.expires_at = now + timedelta(seconds=max(0, EXPIRY_SECONDS - target.age_seconds))
        db.flush()
        status_before, status_after, new_score = _recompute_hazard_trust(db, target)
        _add_audit_event(
            db,
            hazard_id=target.hazard_id,
            event_type="hazard_corroborated",
            actor_vehicle_id=payload.vehicle_id,
            trust_score=new_score,
            status_before=status_before,
            status_after=status_after,
            summary=(
                f"{payload.vehicle_id} independently corroborated {target.hazard_id}; "
                f"trust score updated to {new_score}/100 ({status_after})"
            ),
            is_simulated=payload.is_simulated,
        )

        warning_issued = False
        if status_after == "Corroborated" and new_score >= 70 and target.location_status != "missing":
            warning_issued = True
            _add_audit_event(
                db,
                hazard_id=target.hazard_id,
                event_type="hazard_warning",
                actor_vehicle_id="TrustEngine",
                trust_score=new_score,
                status_before=status_before,
                status_after=status_after,
                summary=f"Hazard warning broadcast for {target.hazard_id} ({target.category} on {target.location})",
                is_simulated=target.is_simulated,
            )

        db.commit()
        db.refresh(target)
        resp = _to_hazard_response(db, target, outcome="corroborated", warning_issued=warning_issued)
        serialized = resp.model_dump(mode="json")
        ws_events.append(("hazard_report_received", serialized))
        ws_events.append(("hazard_corroborated", serialized))
        if warning_issued:
            ws_events.append(
                (
                    "hazard_warning",
                    {
                        "hazard_id": resp.hazard_id,
                        "category": resp.category,
                        "location": resp.location,
                        "trust_score": resp.trust_score,
                        "status": resp.status,
                        "reporting_vehicle": resp.vehicle_id,
                        "corroborating_vehicles": resp.corroborating_vehicles,
                        "source_type": resp.source_type,
                        "is_simulated": resp.is_simulated,
                        "message": f"Verified hazard warning: {resp.category} at {resp.location} (Trust {resp.trust_score}/100)",
                    },
                )
            )
        return resp, ws_events

    # 3. Create a brand new hazard record
    hazard_id = payload.hazard_id.strip() if payload.hazard_id else _next_hazard_id(db)
    existing_same_id = db.scalar(select(Hazard).where(Hazard.hazard_id == hazard_id))
    if existing_same_id is not None:
        raise ValueError(f"Hazard '{hazard_id}' already exists")

    vehicle = db.scalar(select(Vehicle).where(Vehicle.vehicle_id == payload.vehicle_id))
    evaluation = evaluate_hazard_trust(
        confidence=payload.confidence,
        age_seconds=payload.age_seconds,
        vehicle_id=payload.vehicle_id,
        location=norm_loc,
        location_status=norm_loc_status,
        map_x=norm_x,
        map_y=norm_y,
        corroborating_reports=payload.corroborating_reports,
        duplicate_count=0,
        conflict_count=0,
        vehicle_known=vehicle is not None,
        vehicle_online=vehicle.online if vehicle else None,
        vehicle_location=vehicle.location if vehicle else None,
    )

    hazard = Hazard(
        hazard_id=hazard_id,
        category=payload.category,
        object_class=payload.object_class,
        location=norm_loc,
        location_status=norm_loc_status,
        vehicle_id=payload.vehicle_id,
        session_id=payload.session_id,
        tracking_id=payload.tracking_id,
        source_type=payload.source_type,
        age_seconds=payload.age_seconds,
        confidence=payload.confidence,
        trust_score=evaluation.score,
        trust_explanation=evaluation.explanation,
        trust_factors_json=json.dumps([f.model_dump() for f in evaluation.factors]),
        status=evaluation.status,
        risk_level=payload.risk_level,
        corroborating_reports=payload.corroborating_reports,
        duplicate_count=0,
        conflict_count=0,
        map_x=norm_x,
        map_y=norm_y,
        is_simulated=payload.is_simulated,
        expires_at=now + timedelta(seconds=max(0, EXPIRY_SECONDS - payload.age_seconds)),
        created_at=now,
        updated_at=now,
    )
    db.add(hazard)
    db.flush()

    db.add(
        HazardReport(
            report_id=_new_report_id(),
            hazard_id=hazard.hazard_id,
            vehicle_id=payload.vehicle_id,
            category=payload.category,
            object_class=payload.object_class,
            confidence=payload.confidence,
            location=norm_loc,
            location_status=norm_loc_status,
            map_x=norm_x,
            map_y=norm_y,
            session_id=payload.session_id,
            tracking_id=payload.tracking_id,
            report_kind="primary",
            source_type=payload.source_type,
            is_simulated=payload.is_simulated,
            notes=payload.notes or "Primary hazard report",
            reported_at=now,
        )
    )
    _add_audit_event(
        db,
        hazard_id=hazard.hazard_id,
        event_type="hazard_detected" if payload.source_type == "real_ai_detection" else "hazard_report_received",
        actor_vehicle_id=payload.vehicle_id,
        trust_score=evaluation.score,
        status_before=None,
        status_after=evaluation.status,
        summary=(
            f"{payload.vehicle_id} created {hazard.hazard_id} ({hazard.category}, "
            f"location_status={norm_loc_status}, score={evaluation.score}/100, status={evaluation.status})"
        ),
        is_simulated=payload.is_simulated,
    )
    _sync_alert_for_hazard(db, hazard)
    db.commit()
    db.refresh(hazard)

    resp = _to_hazard_response(db, hazard, outcome="created")
    serialized = resp.model_dump(mode="json")
    if payload.source_type == "real_ai_detection":
        ws_events.append(("hazard_detected", serialized))
    ws_events.append(("hazard_report_received", serialized))
    ws_events.append(("hazard_created", serialized))
    return resp, ws_events


def corroborate_hazard(
    db: Session,
    hazard_id: str,
    payload: HazardCorroborateRequest,
) -> tuple[HazardResponse, list[tuple[str, dict]]]:
    """Submit a corroborating or conflicting report directly against an existing hazard_id."""
    target = db.scalar(select(Hazard).where(Hazard.hazard_id == hazard_id))
    if target is None:
        raise KeyError(f"Hazard '{hazard_id}' not found")
    if target.status == "Expired":
        raise ValueError(f"Hazard '{hazard_id}' has already expired")

    create_payload = HazardCreate(
        hazard_id=hazard_id,
        category=payload.category or ("All clear" if payload.action in ("conflict", "clear") else target.category),
        object_class=payload.object_class or target.object_class,
        location=payload.location if payload.location is not None else target.location,
        location_status=payload.location_status or target.location_status,  # type: ignore[arg-type]
        vehicle_id=payload.vehicle_id,
        confidence=payload.confidence,
        risk_level=target.risk_level,
        age_seconds=0,
        map_x=payload.map_x if payload.map_x is not None else target.map_x,
        map_y=payload.map_y if payload.map_y is not None else target.map_y,
        session_id=payload.session_id,
        tracking_id=payload.tracking_id,
        source_type=payload.source_type,
        report_action=payload.action,
        notes=payload.notes,
        is_simulated=payload.is_simulated,
    )
    return submit_hazard_report(db, create_payload)


def create_hazard(db: Session, payload: HazardCreate) -> HazardResponse:
    """Backward-compatible wrapper returning only HazardResponse."""
    resp, _ = submit_hazard_report(db, payload)
    return resp


def ingest_detection_hazards(
    db: Session,
    *,
    session_id: str,
    candidates: list[dict],
    vehicle_id: str = "FG-101",
    location: str | None = None,
    location_status: str | None = None,
    map_x: float | None = None,
    map_y: float | None = None,
) -> tuple[list[HazardResponse], list[tuple[str, dict]]]:
    """Convert deduplicated YOLO tracked objects into structured persisted hazard events."""
    created: list[HazardResponse] = []
    all_ws_events: list[tuple[str, dict]] = []

    for item in candidates:
        obj_class = str(item["object_class"])
        display_label = str(item["display_label"])
        confidence_pct = int(item["confidence_pct"])
        tracking_id = item.get("tracking_id")
        timestamp_sec = item.get("timestamp_sec", 0.0)
        category = _category_from_object_class(obj_class, display_label)

        # Deduplicate inside the same session + tracking_id
        if tracking_id is not None:
            existing = db.scalar(
                select(Hazard).where(
                    Hazard.session_id == session_id,
                    Hazard.tracking_id == int(tracking_id),
                )
            )
            if existing is not None:
                continue

        payload = HazardCreate(
            category=category,
            object_class=obj_class,
            location=location,
            location_status=location_status,  # type: ignore[arg-type]
            vehicle_id=vehicle_id,
            confidence=confidence_pct,
            risk_level=_infer_risk_level(obj_class),
            age_seconds=0,
            map_x=map_x,
            map_y=map_y,
            session_id=session_id,
            tracking_id=tracking_id,
            source_type="real_ai_detection",
            report_action="report",
            notes=(
                f"YOLOv8 detection in session {session_id} at {timestamp_sec}s "
                f"(track_id={tracking_id if tracking_id is not None else 'untracked'}). "
                f"Vehicle ID {vehicle_id} is a simulated prototype identity."
            ),
            is_simulated=False,
        )
        resp, ws_events = submit_hazard_report(db, payload)
        created.append(resp)
        all_ws_events.extend(ws_events)

    return created, all_ws_events


def expire_stale_hazards(
    db: Session,
    *,
    hazard_id: str | None = None,
    ttl_seconds: int = EXPIRY_SECONDS,
    force_expire: bool = False,
) -> tuple[list[HazardResponse], list[tuple[str, dict]]]:
    """Expire stale hazards past TTL (or force-expire a target hazard for lifecycle testing)."""
    now = _utcnow()
    stmt = select(Hazard).where(Hazard.status != "Expired")
    if hazard_id:
        stmt = stmt.where(Hazard.hazard_id == hazard_id)

    candidates = db.scalars(stmt).all()
    expired_responses: list[HazardResponse] = []
    ws_events: list[tuple[str, dict]] = []

    for row in candidates:
        elapsed = (now - _ensure_aware(row.updated_at)).total_seconds()
        effective_age = max(row.age_seconds, int(elapsed))
        should_expire = force_expire or (effective_age >= ttl_seconds)
        if not should_expire:
            continue

        status_before = row.status
        row.age_seconds = max(row.age_seconds, ttl_seconds)
        row.status = "Expired"
        row.trust_score = 0
        row.trust_explanation = (
            f"Expired after {row.age_seconds}s (TTL={ttl_seconds}s) without fresh confirmation. "
            "Rule-based heuristic score, not a calibrated probability."
        )
        row.updated_at = now
        _sync_alert_for_hazard(db, row)
        _add_audit_event(
            db,
            hazard_id=row.hazard_id,
            event_type="hazard_expired",
            actor_vehicle_id="LifecycleMonitor",
            trust_score=0,
            status_before=status_before,
            status_after="Expired",
            summary=f"Hazard {row.hazard_id} marked Expired (age {row.age_seconds}s >= TTL {ttl_seconds}s)",
            is_simulated=row.is_simulated,
        )
        db.flush()
        resp = _to_hazard_response(db, row, outcome="expired")
        expired_responses.append(resp)
        ws_events.append(("hazard_expired", resp.model_dump(mode="json")))

    if expired_responses:
        db.commit()

    return expired_responses, ws_events


def get_trust_network_summary(db: Session, hazard_id: str | None = None) -> TrustNetworkResponse:
    """Return a live trust-engine evaluation summary and timeline for the Hazard Trust Network view."""
    all_hazards = list_hazards(db)
    target = None
    if hazard_id:
        target = next((h for h in all_hazards if h.hazard_id == hazard_id), None)
    if target is None:
        # Prefer newest real AI detection hazard if present, else HZ-1048, else first
        target = next(
            (h for h in all_hazards if h.source_type == "real_ai_detection" and h.status != "Expired"),
            next((h for h in all_hazards if h.hazard_id == "HZ-1048"), all_hazards[0]),
        )

    vehicle = db.scalar(select(Vehicle).where(Vehicle.vehicle_id == target.vehicle_id))
    evaluation = evaluate_hazard_trust(
        confidence=target.confidence,
        age_seconds=target.age_seconds,
        vehicle_id=target.vehicle_id,
        location=target.location,
        location_status=target.location_status,
        map_x=target.map_x,
        map_y=target.map_y,
        corroborating_reports=target.corroborating_reports,
        duplicate_count=target.duplicate_count,
        conflict_count=target.conflict_count,
        vehicle_known=vehicle is not None,
        vehicle_online=vehicle.online if vehicle else None,
        vehicle_location=vehicle.location if vehicle else None,
    )

    approaching = [
        v.vehicle_id
        for v in db.scalars(
            select(Vehicle).where(Vehicle.online.is_(True), Vehicle.vehicle_id != target.vehicle_id).limit(3)
        ).all()
    ]
    if target.status != "Corroborated" or evaluation.score < 70 or target.location_status == "missing":
        approaching = []

    return TrustNetworkResponse(
        featured_hazard_id=target.hazard_id,
        featured_category=target.category,
        featured_location=target.location,
        location_status=target.location_status,
        source_type=target.source_type,
        reporting_vehicle=target.vehicle_id,
        corroborating_vehicle=target.corroborating_vehicles[0] if target.corroborating_vehicles else None,
        corroborating_vehicles=target.corroborating_vehicles,
        conflicting_vehicles=target.conflicting_vehicles,
        approaching_vehicle=approaching[0] if approaching else None,
        approaching_vehicles=approaching,
        duplicate_count=target.duplicate_count,
        conflict_count=target.conflict_count,
        evaluation=evaluation,
        reports=target.reports,
        timeline=target.timeline,
        evaluated_hazards_count=len(all_hazards),
        corroborated_hazards_count=sum(1 for h in all_hazards if h.status == "Corroborated"),
        pending_hazards_count=sum(1 for h in all_hazards if h.status == "Pending"),
        rejected_hazards_count=sum(1 for h in all_hazards if h.status == "Rejected"),
        expired_hazards_count=sum(1 for h in all_hazards if h.status == "Expired"),
        is_simulated=target.is_simulated,
    )
