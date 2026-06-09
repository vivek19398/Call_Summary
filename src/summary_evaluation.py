"""Deterministic normalization for LLM summary evaluation results."""

from __future__ import annotations

from typing import Any


CRITERIA = (
    "groundedness",
    "caller_accuracy",
    "critical_facts",
    "action_accuracy",
    "completeness",
    "professionalism",
    "format_compliance",
    "privacy",
)

EVALUATION_PROFILES = {
    "balanced": {
        "label": "Balanced",
        "description": "Even quality assessment for CRM handoff.",
        "weights": {
            "groundedness": 25,
            "caller_accuracy": 15,
            "critical_facts": 15,
            "action_accuracy": 15,
            "completeness": 10,
            "professionalism": 5,
            "format_compliance": 10,
            "privacy": 5,
        },
    },
    "claims_accuracy": {
        "label": "Claims accuracy",
        "description": "Prioritises parties, critical facts, and actions.",
        "weights": {
            "groundedness": 25,
            "caller_accuracy": 20,
            "critical_facts": 25,
            "action_accuracy": 15,
            "completeness": 10,
            "professionalism": 2,
            "format_compliance": 2,
            "privacy": 1,
        },
    },
    "compliance_privacy": {
        "label": "Compliance and privacy",
        "description": "Places additional weight on privacy-safe output.",
        "weights": {
            "groundedness": 20,
            "caller_accuracy": 10,
            "critical_facts": 10,
            "action_accuracy": 10,
            "completeness": 5,
            "professionalism": 5,
            "format_compliance": 10,
            "privacy": 30,
        },
    },
}


def evaluation_profiles() -> list[dict[str, str]]:
    return [
        {
            "id": profile_id,
            "label": profile["label"],
            "description": profile["description"],
        }
        for profile_id, profile in EVALUATION_PROFILES.items()
    ]


def validate_profile(profile_id: str) -> str:
    selected = (profile_id or "balanced").strip()
    if selected not in EVALUATION_PROFILES:
        raise ValueError("Select a valid evaluation profile.")
    return selected


def profile_prompt(profile_id: str) -> str:
    profile = EVALUATION_PROFILES[validate_profile(profile_id)]
    weights = ", ".join(
        f"{criterion} {weight}%"
        for criterion, weight in profile["weights"].items()
    )
    return (
        f"{profile['label']}: {profile['description']} "
        f"Application weights: {weights}."
    )


def normalize_evaluation(
    result: dict[str, Any],
    profile_id: str,
    format_valid: bool,
) -> dict[str, Any]:
    profile_id = validate_profile(profile_id)
    weights = EVALUATION_PROFILES[profile_id]["weights"]
    raw_criteria = result.get("criteria")
    if not isinstance(raw_criteria, dict):
        raw_criteria = {}

    criteria = {}
    for name in CRITERIA:
        raw = raw_criteria.get(name)
        if not isinstance(raw, dict):
            raw = {}
        score = _score(raw.get("score"))
        if name == "format_compliance" and not format_valid:
            score = min(score, 40)
        criteria[name] = {
            "score": score,
            "reason": str(raw.get("reason", "")).strip()[:500],
        }

    overall_score = round(
        sum(criteria[name]["score"] * weights[name] for name in CRITERIA) / 100
    )
    minimum_score = min(item["score"] for item in criteria.values())
    if overall_score >= 85 and minimum_score >= 70:
        verdict = "good"
    elif overall_score >= 65 and minimum_score >= 45:
        verdict = "okay"
    else:
        verdict = "bad"

    return {
        "profile": profile_id,
        "profile_label": EVALUATION_PROFILES[profile_id]["label"],
        "verdict": verdict,
        "llm_verdict": str(result.get("verdict", "unknown")).lower(),
        "overall_score": overall_score,
        "confidence": _score(result.get("confidence")),
        "criteria": criteria,
        "strengths": _string_list(result.get("strengths")),
        "issues": _string_list(result.get("issues")),
        "recommended_improvements": _string_list(
            result.get("recommended_improvements")
        ),
    }


def _score(value: Any) -> int:
    try:
        return max(0, min(100, int(value)))
    except (TypeError, ValueError):
        return 0


def _string_list(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    return [
        str(item).strip()[:500]
        for item in value
        if str(item).strip()
    ][:8]
