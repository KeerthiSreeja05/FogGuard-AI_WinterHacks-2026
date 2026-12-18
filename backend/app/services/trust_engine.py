"""Transparent rule-based heuristic trust engine for FogGuard AI (Phase 3).

Evaluates six explicit dimensions:
1. Report freshness (age_seconds)
2. Source vehicle identity (known/online fleet status)
3. Location consistency (provided/simulated/missing location & schematic bounds)
4. Independent corroboration (distinct confirming vehicles)
5. Detection confidence (reported detector confidence)
6. Duplicate and conflicting reports (deduplication & contradiction penalty)

Verification statuses:
- Pending
- Corroborated
- Rejected
- Expired

All resulting trust scores (0-100) are deterministic rule-based heuristics and
are explicitly marked as NOT being calibrated probabilities.
"""

from app.schemas.hazard import TrustEvaluation, TrustFactor

MONITORED_CORRIDORS = (
    "i-84",
    "i-405",
    "i-5",
    "us-26",
    "belmont",
    "broadway",
    "market",
    "portland",
)

WEIGHTS = {
    "freshness": 0.20,
    "vehicle_identity": 0.15,
    "location_consistency": 0.20,
    "corroboration": 0.25,
    "detection_confidence": 0.20,
    "duplicate_conflict": 0.15,
}

EXPIRY_SECONDS = 900


def _score_freshness(age_seconds: int) -> tuple[int, str]:
    if age_seconds >= EXPIRY_SECONDS:
        return 0, f"Report age ({age_seconds}s) reached or exceeded the {EXPIRY_SECONDS}s (15 min) expiry limit."
    if age_seconds <= 60:
        return 98, f"Fresh report received {age_seconds}s ago (<= 60s)."
    if age_seconds <= 180:
        return 92, f"Recent report received {age_seconds}s ago (<= 3 min)."
    if age_seconds <= 360:
        return 76, f"Report is {age_seconds}s old (3-6 min window)."
    if age_seconds <= 600:
        return 55, f"Aging report ({age_seconds}s old; 6-10 min window)."
    return 30, f"Near-expiry report ({age_seconds}s old; > 10 min)."


def _score_vehicle_identity(
    vehicle_id: str,
    vehicle_known: bool,
    vehicle_online: bool | None,
) -> tuple[int, str]:
    if vehicle_known and vehicle_online:
        return 95, f"{vehicle_id} is a registered, currently online simulated fleet vehicle."
    if vehicle_known:
        return 68, f"{vehicle_id} is registered in the fleet directory but currently offline."
    return 40, f"{vehicle_id} is unregistered in the fleet directory (lower identity trust)."


def _corridor_token(location: str) -> str:
    return location.split(",")[0].strip().lower()


def _score_location_consistency(
    *,
    location: str,
    location_status: str,
    vehicle_location: str | None,
    map_x: float | None,
    map_y: float | None,
) -> tuple[int, str]:
    if location_status == "missing" or not location.strip():
        return 12, "Location data is missing; cannot verify corridor consistency or map placement."

    has_coords = map_x is not None and map_y is not None
    in_bounds = has_coords and (0.0 <= float(map_x) <= 100.0 and 0.0 <= float(map_y) <= 100.0)
    if has_coords and not in_bounds:
        return 18, f"Schematic map position ({map_x}, {map_y}) is outside monitored bounds."

    lower_loc = location.lower()
    known_corridor = any(token in lower_loc for token in MONITORED_CORRIDORS)
    sim_tag = " (labelled simulated location)" if location_status == "simulated" else " (source-provided location)"

    if vehicle_location and _corridor_token(vehicle_location) == _corridor_token(location):
        return 94, f"Report location '{location}'{sim_tag} aligns with vehicle corridor."
    if known_corridor:
        return 84, f"Report location '{location}'{sim_tag} lies on a monitored corridor."
    return 62, f"Location '{location}'{sim_tag} is present but outside primary monitored corridors."


def _score_corroboration(corroborating_reports: int) -> tuple[int, str]:
    if corroborating_reports >= 2:
        return 96, f"Confirmed by {corroborating_reports} independent corroborating vehicles."
    if corroborating_reports == 1:
        return 82, "Confirmed by 1 independent corroborating vehicle."
    return 28, "Single-source report with no independent corroboration yet."


def _score_confidence(confidence: int) -> tuple[int, str]:
    clamped = max(0, min(100, confidence))
    return clamped, f"Reported detection confidence is {clamped}% (uncalibrated detector input)."


def _score_duplicate_conflict(
    *,
    duplicate_count: int,
    conflict_count: int,
    corroborating_reports: int,
) -> tuple[int, int, str]:
    """Return (factor_score_0_100, penalty_points, rationale)."""
    penalty = 0
    notes: list[str] = []

    if duplicate_count > 0:
        dup_penalty = min(10, max(0, duplicate_count - 1) * 3)
        penalty += dup_penalty
        notes.append(f"{duplicate_count} duplicate report(s) deduplicated without boosting corroboration")

    if conflict_count > 0:
        conflict_penalty = min(55, conflict_count * 28)
        penalty += conflict_penalty
        notes.append(f"{conflict_count} conflicting report(s) reduced score by {conflict_penalty} pts")

    if not notes:
        return 100, 0, "No duplicate spam or conflicting vehicle observations detected."

    factor_score = max(0, 100 - (conflict_count * 45) - (duplicate_count * 8))
    if conflict_count > corroborating_reports and conflict_count > 0:
        factor_score = min(factor_score, 15)

    return factor_score, penalty, "; ".join(notes) + "."


def evaluate_hazard_trust(
    *,
    confidence: int,
    age_seconds: int,
    vehicle_id: str,
    location: str,
    location_status: str = "simulated",
    map_x: float | None = None,
    map_y: float | None = None,
    corroborating_reports: int = 0,
    duplicate_count: int = 0,
    conflict_count: int = 0,
    vehicle_known: bool = True,
    vehicle_online: bool | None = True,
    vehicle_location: str | None = None,
) -> TrustEvaluation:
    """Compute a transparent, rule-based heuristic trust score (0-100) and status."""
    freshness_score, freshness_note = _score_freshness(age_seconds)
    identity_score, identity_note = _score_vehicle_identity(vehicle_id, vehicle_known, vehicle_online)
    location_score, location_note = _score_location_consistency(
        location=location,
        location_status=location_status,
        vehicle_location=vehicle_location,
        map_x=map_x,
        map_y=map_y,
    )
    corroboration_score, corroboration_note = _score_corroboration(corroborating_reports)
    confidence_score, confidence_note = _score_confidence(confidence)
    integrity_score, penalty_pts, integrity_note = _score_duplicate_conflict(
        duplicate_count=duplicate_count,
        conflict_count=conflict_count,
        corroborating_reports=corroborating_reports,
    )

    # Core 5 weighted factors sum to 1.00; integrity factor applies explicit adjustment
    base_weighted = (
        freshness_score * WEIGHTS["freshness"]
        + identity_score * WEIGHTS["vehicle_identity"]
        + location_score * WEIGHTS["location_consistency"]
        + corroboration_score * WEIGHTS["corroboration"]
        + confidence_score * WEIGHTS["detection_confidence"]
    )

    factors = [
        TrustFactor(
            key="freshness",
            label="Report freshness",
            score=freshness_score,
            weight=WEIGHTS["freshness"],
            weighted_contribution=round(freshness_score * WEIGHTS["freshness"], 2),
            rationale=freshness_note,
        ),
        TrustFactor(
            key="vehicle_identity",
            label="Source vehicle identity",
            score=identity_score,
            weight=WEIGHTS["vehicle_identity"],
            weighted_contribution=round(identity_score * WEIGHTS["vehicle_identity"], 2),
            rationale=identity_note,
        ),
        TrustFactor(
            key="location_consistency",
            label="Location consistency",
            score=location_score,
            weight=WEIGHTS["location_consistency"],
            weighted_contribution=round(location_score * WEIGHTS["location_consistency"], 2),
            rationale=location_note,
        ),
        TrustFactor(
            key="corroboration",
            label="Independent corroboration",
            score=corroboration_score,
            weight=WEIGHTS["corroboration"],
            weighted_contribution=round(corroboration_score * WEIGHTS["corroboration"], 2),
            rationale=corroboration_note,
        ),
        TrustFactor(
            key="detection_confidence",
            label="Detection confidence",
            score=confidence_score,
            weight=WEIGHTS["detection_confidence"],
            weighted_contribution=round(confidence_score * WEIGHTS["detection_confidence"], 2),
            rationale=confidence_note,
        ),
        TrustFactor(
            key="duplicate_conflict",
            label="Duplicate & conflict integrity",
            score=integrity_score,
            weight=WEIGHTS["duplicate_conflict"],
            weighted_contribution=round(integrity_score * WEIGHTS["duplicate_conflict"], 2),
            rationale=integrity_note,
        ),
    ]

    if age_seconds >= EXPIRY_SECONDS:
        final_score = 0
        status = "Expired"
        explanation = (
            f"Trust score set to 0/100 (Expired) because report age ({age_seconds}s) reached "
            f"the {EXPIRY_SECONDS}s TTL. Rule-based heuristic score, not a calibrated probability."
        )
    else:
        final_score = max(0, min(100, round(base_weighted - penalty_pts)))
        missing_loc = location_status == "missing"

        # Determine verification status: Pending | Corroborated | Rejected | Expired
        if conflict_count > corroborating_reports and conflict_count >= 1:
            status = "Rejected"
        elif final_score < 40 or (missing_loc and confidence_score < 60):
            status = "Rejected"
        elif corroborating_reports >= 1 and final_score >= 70 and not missing_loc and conflict_count == 0:
            status = "Corroborated"
        elif corroborating_reports >= 2 and final_score >= 75 and not missing_loc:
            status = "Corroborated"
        else:
            status = "Pending"

        parts = ", ".join(f"{f.label}: {f.score}/100" for f in factors)
        penalty_note = f" (conflict/duplicate penalty: -{penalty_pts} pts)" if penalty_pts else ""
        explanation = (
            f"Heuristic score {final_score}/100 ({status}){penalty_note} across [{parts}]. "
            "Rule-based heuristic score, not a calibrated probability."
        )

    return TrustEvaluation(
        score=final_score,
        status=status,
        is_calibrated_probability=False,
        disclaimer="Rule-based heuristic trust score (0-100), not a calibrated probability.",
        factors=factors,
        explanation=explanation,
    )
