from datetime import datetime, timezone
import math

from app.schemas.agents import MatchScoreBreakdown


def _parse_dt(value: str | datetime) -> datetime:
    if isinstance(value, datetime):
        dt = value
    else:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def _token_overlap(a: list[str], b: list[str]) -> float:
    tokens_a = {t.strip().lower() for item in a for t in item.split() if t.strip()}
    tokens_b = {t.strip().lower() for item in b for t in item.split() if t.strip()}
    if not tokens_a or not tokens_b:
        return 0.0
    return len(tokens_a & tokens_b) / len(tokens_a | tokens_b)


def compute_match_score(
    lost_report: dict,
    found_report: dict,
    semantic_similarity: float,
) -> MatchScoreBreakdown:
    """Compute a deterministic, explainable weighted match score in [0, 1]."""
    matching_evidence: list[str] = []
    conflicting_evidence: list[str] = []
    conflict_flags: list[str] = []

    l_attrs = lost_report.get("extracted_attributes") or {}
    f_attrs = found_report.get("extracted_attributes") or {}

    # 1. Attribute score (0.35 weight)
    attr_checks: list[float] = []

    l_cat = (lost_report.get("category") or "").lower()
    f_cat = (found_report.get("category") or "").lower()
    if l_cat and f_cat:
        if l_cat == f_cat:
            attr_checks.append(1.0)
            matching_evidence.append(f"Same category: {l_cat}")
        else:
            attr_checks.append(0.0)
            conflicting_evidence.append(f"Category mismatch: {l_cat} vs {f_cat}")

    l_color = (l_attrs.get("primary_color") or "").strip().lower()
    f_color = (f_attrs.get("primary_color") or "").strip().lower()
    if l_color and f_color:
        if l_color == f_color or l_color in f_color or f_color in l_color:
            attr_checks.append(1.0)
            matching_evidence.append(f"Matching primary color: {l_color}")
        else:
            attr_checks.append(0.0)
            conflicting_evidence.append(f"Color mismatch: {l_color} vs {f_color}")

    l_brand = (l_attrs.get("brand_model") or "").strip().lower()
    f_brand = (f_attrs.get("brand_model") or "").strip().lower()
    if l_brand and f_brand:
        if l_brand in f_brand or f_brand in l_brand:
            attr_checks.append(1.0)
            matching_evidence.append(f"Matching brand/model: {l_brand}")
        else:
            attr_checks.append(0.2)
            conflicting_evidence.append(f"Brand/model differs: {l_brand} vs {f_brand}")

    l_mat = (l_attrs.get("material") or "").strip().lower()
    f_mat = (f_attrs.get("material") or "").strip().lower()
    if l_mat and f_mat:
        if l_mat == f_mat or l_mat in f_mat or f_mat in l_mat:
            attr_checks.append(1.0)
            matching_evidence.append(f"Matching material: {l_mat}")
        else:
            attr_checks.append(0.2)

    l_feat = l_attrs.get("distinctive_features") or []
    f_feat = f_attrs.get("distinctive_features") or []
    if l_feat and f_feat:
        feat_overlap = _token_overlap(l_feat, f_feat)
        attr_checks.append(feat_overlap)
        if feat_overlap > 0.2:
            matching_evidence.append("Overlapping distinctive features")

    if l_attrs.get("image_quality") in ("blurry", "no_image") or f_attrs.get(
        "image_quality"
    ) in ("blurry", "no_image"):
        conflict_flags.append("incomplete_visual_evidence")

    attribute_score = sum(attr_checks) / len(attr_checks) if attr_checks else 0.5

    # 2. Semantic score (0.30 weight)
    semantic_score = max(0.0, min(1.0, float(semantic_similarity)))
    if semantic_score >= 0.75:
        matching_evidence.append("High semantic description similarity")

    # 3. Location proximity score (0.20 weight)
    l_zone = (lost_report.get("location_zone") or "").strip().lower()
    f_zone = (found_report.get("location_zone") or "").strip().lower()
    if l_zone and f_zone:
        if l_zone == f_zone:
            location_score = 1.0
            matching_evidence.append(f"Same location zone: {lost_report.get('location_zone')}")
        elif l_zone in f_zone or f_zone in l_zone:
            location_score = 0.7
            matching_evidence.append("Overlapping location zone")
        else:
            location_score = 0.2
            conflicting_evidence.append(
                f"Different zones: {lost_report.get('location_zone')} vs {found_report.get('location_zone')}"
            )
            conflict_flags.append("different_location_zone")
    else:
        location_score = 0.5

    # 4. Time plausibility score (0.15 weight)
    l_time = _parse_dt(lost_report["occurred_at"])
    f_time = _parse_dt(found_report["occurred_at"])
    diff_hours = (f_time - l_time).total_seconds() / 3600.0
    if diff_hours < -2.0:
        # Found more than 2 hours before reported lost (possible user typo)
        time_score = 0.25
        conflicting_evidence.append("Found timestamp precedes lost timestamp by >2h")
        conflict_flags.append("found_before_lost_reported")
    else:
        days = max(0.0, diff_hours) / 24.0
        time_score = math.exp(-0.15 * days)
        if days <= 2.0:
            matching_evidence.append("Plausible timeline (within 48 hours)")

    total_score = (
        0.35 * attribute_score
        + 0.30 * semantic_score
        + 0.20 * location_score
        + 0.15 * time_score
    )
    total_score = round(max(0.0, min(1.0, total_score)), 4)

    if total_score >= 0.75:
        label = "Strong Evidence"
    elif total_score >= 0.55:
        label = "Moderate Evidence"
    else:
        label = "Weak Evidence"

    return MatchScoreBreakdown(
        attribute_score=round(attribute_score, 4),
        semantic_score=round(semantic_score, 4),
        location_score=round(location_score, 4),
        time_score=round(time_score, 4),
        total_score=total_score,
        matching_evidence=matching_evidence,
        conflicting_evidence=conflicting_evidence,
        conflict_flags=conflict_flags,
        evidence_label=label,
    )

