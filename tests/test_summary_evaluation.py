from src.summary_evaluation import normalize_evaluation


def _evaluation(score: int) -> dict:
    criteria = {
        name: {"score": score, "reason": "Checked against the call."}
        for name in (
            "groundedness",
            "caller_accuracy",
            "critical_facts",
            "action_accuracy",
            "completeness",
            "professionalism",
            "format_compliance",
            "privacy",
        )
    }
    return {
        "verdict": "good",
        "confidence": 90,
        "criteria": criteria,
        "strengths": ["Accurate."],
        "issues": [],
        "recommended_improvements": [],
    }


def test_normalized_evaluation_assigns_good_verdict():
    result = normalize_evaluation(_evaluation(90), "balanced", True)

    assert result["overall_score"] == 90
    assert result["verdict"] == "good"


def test_invalid_format_caps_format_score_and_changes_verdict():
    result = normalize_evaluation(_evaluation(90), "balanced", False)

    assert result["criteria"]["format_compliance"]["score"] == 40
    assert result["verdict"] == "bad"


def test_claims_profile_weights_critical_facts_more_heavily():
    raw = _evaluation(80)
    raw["criteria"]["critical_facts"]["score"] = 100

    balanced = normalize_evaluation(raw, "balanced", True)
    claims = normalize_evaluation(raw, "claims_accuracy", True)

    assert claims["overall_score"] > balanced["overall_score"]
