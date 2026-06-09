from src.analytics import CRMAnalytics
from src.privacy import PIIEntity, PrivacyService
from src.storage import LayeredStore


def test_crm_analytics_aggregates_calls_topics_and_agents(tmp_path):
    store = LayeredStore(tmp_path)
    privacy = PrivacyService("hash-secret", "encryption-secret")
    agent_token, agent_hash = privacy.token_for("AGENT", "Sarah Mitchell")
    name_token, name_hash = privacy.token_for("NAME", "Sarah Mitchell")

    store.upsert(
        "refined",
        "call_details",
        [
            {
                "call_id": "call-1",
                "direction": "Inbound",
                "start_time": "2026-06-09T10:00:00Z",
                "end_time": "2026-06-09T10:05:00Z",
                "duration_seconds": 300,
                "language": "English",
            }
        ],
    )
    store.upsert(
        "refined",
        "participant_details",
        [
            {
                "call_id": "call-1",
                "participant_id": agent_token,
                "participant_role": "agent",
                "relationship_to_claim": "claims handler",
                "organization_token": "Unknown",
                "is_agent": True,
                "source_speaker_label_hash": "speaker-hash",
                "participant_sequence": 1,
            }
        ],
    )
    store.upsert(
        "refined",
        "topics",
        [
            {
                "call_id": "call-1",
                "topic_id": "topic-1",
                "topic": "Claim status",
                "subtopic": "Assessor review",
                "sentiment": "neutral",
                "outcome": "information_provided",
            }
        ],
    )
    store.upsert(
        "analysis",
        "agent_performance",
        [
            {
                "call_id": "call-1",
                "agent_id": agent_token,
                "empathy_score": 80,
                "clarity_score": 90,
                "compliance_score": 70,
                "resolution_score": 100,
                "strengths": ["Clear timeline"],
                "coaching_opportunities": ["Improve verification"],
            }
        ],
    )
    store.upsert(
        "analysis",
        "findings",
        [
            {
                "call_id": "call-1",
                "finding_id": "finding-1",
                "category": "compliance",
                "severity": "medium",
                "speaker_id": agent_token,
                "evidence": "Verification was incomplete.",
                "recommended_action": "Coach on verification.",
            }
        ],
    )
    store.upsert(
        "analysis",
        "summary_evaluations",
        [
            {
                "evaluation_id": "evaluation-1",
                "call_id": "call-1",
                "evaluated_at": "2026-06-09T10:07:00Z",
                "generation_model": "openai/gpt-5.4",
                "evaluator_model": "google/gemini-2.5-flash",
                "evaluation_profile": "balanced",
                "summary_sha256": "hash",
                "summary": "Summary",
                "overall_score": 91,
                "verdict": "good",
                "llm_verdict": "good",
                "confidence": 95,
                "groundedness_score": 94,
                "caller_accuracy_score": 90,
                "critical_facts_score": 92,
                "action_accuracy_score": 88,
                "completeness_score": 90,
                "professionalism_score": 93,
                "format_compliance_score": 100,
                "privacy_score": 100,
                "criteria": {},
                "strengths": ["Accurate"],
                "issues": [],
                "recommended_improvements": [],
            }
        ],
    )
    store.upsert(
        "summary",
        "call_summaries",
        [
            {
                "call_id": "call-1",
                "generated_at": "2026-06-09T10:06:00Z",
                "summary": "Summary",
                "character_count": 7,
                "is_valid": True,
            }
        ],
    )
    store.upsert(
        "restricted",
        "pii_mapping",
        [
            {
                "call_id": "call-1",
                "entity_type": "NAME",
                "entity_hash": name_hash,
                "token": name_token,
                "encrypted_value": privacy.encrypt("Sarah Mitchell"),
                "detection_source": "participant",
            }
        ],
    )

    dashboard = CRMAnalytics(store, privacy).dashboard()

    assert dashboard["kpis"]["total_calls"] == 1
    assert dashboard["kpis"]["average_duration"] == "5m 00s"
    assert dashboard["kpis"]["resolution_rate"] == 100
    assert dashboard["kpis"]["average_agent_score"] == 85
    assert dashboard["kpis"]["average_summary_evaluation"] == 91
    assert dashboard["agents"][0]["agent_name"] == "Sarah Mitchell"
    assert dashboard["agents"][0]["coaching_area"] == "Improve verification"
    assert dashboard["topics"][0]["topic"] == "Claim status"
    assert dashboard["concerns"][0]["category"] == "compliance"
    assert dashboard["model_evaluations"][0]["generation_model"] == "openai/gpt-5.4"
    assert dashboard["model_evaluations"][0]["good_rate"] == 100
