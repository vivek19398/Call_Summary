import io

from src.app import create_app
from src.pipeline import PipelineResult


SUMMARY = """Caller: [CUSTOMER_ABC123], policyholder, inbound

Subject:
Update on vehicle repairs

Executive Summary:
The policyholder called for an update on vehicle repairs.
- Repairs are expected to finish Friday

Next Steps:
[COMPANY]: Call the policyholder when repairs are complete
Other: None"""


class FakePipeline:
    audit_events: list[dict] = []

    def process(
        self,
        transcript: str,
        source_name: str,
        evaluation_profile: str = "balanced",
    ) -> PipelineResult:
        assert transcript
        assert source_name
        assert evaluation_profile == "balanced"
        return PipelineResult(
            call_id="call-123",
            summary=SUMMARY,
            character_count=len(SUMMARY),
            participant_count=2,
            topic_count=1,
            finding_count=1,
            pii_entity_count=3,
            generation_model="openai/gpt-5.4",
            evaluator_model="google/gemini-2.5-flash",
            evaluation={
                "profile": "balanced",
                "profile_label": "Balanced",
                "verdict": "good",
                "llm_verdict": "good",
                "overall_score": 91,
                "confidence": 94,
                "criteria": {
                    "groundedness": {"score": 95, "reason": "Supported."},
                    "caller_accuracy": {"score": 90, "reason": "Correct."},
                },
                "strengths": ["Clear handoff."],
                "issues": [],
                "recommended_improvements": [],
            },
        )

    def privileged_pii_view(self, call_id: str) -> list[dict]:
        if call_id != "call-123":
            return []
        return [
            {
                "call_id": call_id,
                "entity_type": "NAME",
                "entity_hash": "abc",
                "token": "[NAME_ABC]",
                "actual_value": "Alex Smith",
                "detection_source": "ai",
            }
        ]

    def audit_pii_access(self, call_id: str, actor_id: str, record_count: int) -> None:
        self.audit_events.append(
            {
                "call_id": call_id,
                "actor_id": actor_id,
                "record_count": record_count,
            }
        )

    def list_processed_calls(self) -> list[dict]:
        return [
            {
                "call_id": "call-123",
                "generated_at": "2026-06-09T10:00:00Z",
                "character_count": len(SUMMARY),
                "is_valid": True,
            }
        ]

    def product_owner_view(self, call_id: str) -> dict:
        if call_id != "call-123":
            return {
                "summary": [],
                "participants": [],
                "topics": [],
                "content": [],
                "findings": [],
                "agent_performance": [],
                "pii_mapping": [],
            }
        return {
            "summary": [
                {
                    "call_id": call_id,
                    "summary": SUMMARY.replace("[CUSTOMER_ABC123]", "Alex Smith"),
                }
            ],
            "participants": [
                {
                    "call_id": call_id,
                    "participant_id": "Alex Smith",
                    "participant_role": "customer",
                }
            ],
            "topics": [{"call_id": call_id, "topic": "Vehicle repairs"}],
            "content": [
                {
                    "call_id": call_id,
                    "redacted_content": "Alex Smith requested an update.",
                }
            ],
            "findings": [{"call_id": call_id, "category": "pii_exposure"}],
            "agent_performance": [
                {"call_id": call_id, "agent_id": "Agent Jones", "clarity_score": 90}
            ],
            "pii_mapping": [
                {
                    "entity_type": "NAME",
                    "actual_value": "Alex Smith",
                    "detection_source": "ai",
                }
            ],
        }

    def answer_question(self, call_id: str, question: str) -> str:
        assert call_id == "call-123"
        assert question == "What happens next?"
        return "The company will call when repairs are complete."


class FakeAnalytics:
    def dashboard(self) -> dict:
        return {
            "kpis": {
                "total_calls": 2,
                "average_duration": "4m 30s",
                "resolution_rate": 50,
                "average_agent_score": 84,
                "average_summary_evaluation": 91,
                "high_risk_findings": 1,
                "valid_summary_rate": 100,
            },
            "agents": [
                {
                    "agent_name": "Agent Jones",
                    "call_count": 2,
                    "overall_score": 84,
                    "empathy_score": 80,
                    "clarity_score": 90,
                    "compliance_score": 76,
                    "resolution_score": 90,
                    "top_strength": "Clear explanations",
                    "coaching_area": "Improve verification",
                }
            ],
            "topics": [
                {
                    "topic": "Claim status",
                    "call_count": 2,
                    "average_duration": "4m 30s",
                    "top_outcome": "information_provided",
                    "top_sentiment": "neutral",
                }
            ],
            "concerns": [
                {
                    "severity": "high",
                    "category": "compliance",
                    "agent": "Agent Jones",
                    "evidence": "Verification was incomplete.",
                    "recommended_action": "Coach on verification.",
                }
            ],
            "calls": [
                {
                    "call_id": "call-123",
                    "start_time": "2026-06-09",
                    "direction": "Inbound",
                    "duration": "4m 30s",
                    "agent": "Agent Jones",
                    "topics": "Claim status",
                    "agent_score": 84,
                    "finding_count": 1,
                }
            ],
            "model_evaluations": [
                {
                    "generation_model": "openai/gpt-5.4",
                    "evaluator_model": "google/gemini-2.5-flash",
                    "profile": "balanced",
                    "run_count": 2,
                    "average_score": 91,
                    "good_rate": 100,
                    "groundedness_score": 95,
                    "critical_facts_score": 90,
                    "action_accuracy_score": 88,
                    "privacy_score": 100,
                }
            ],
            "max_topic_count": 2,
            "has_data": True,
        }


class FakeSQLWorkbench:
    def catalog(self) -> list[dict]:
        return [
            {
                "name": "refined_call_details",
                "layer": "refined",
                "description": "Call metadata.",
                "row_count": 2,
                "available": True,
                "columns": [
                    {"name": "call_id", "type": "text"},
                    {"name": "duration_seconds", "type": "integer"},
                ],
            }
        ]

    def execute(self, query: str) -> dict:
        assert query == "SELECT call_id FROM refined_call_details"
        return {
            "columns": ["call_id"],
            "rows": [["call-123"]],
            "row_count": 1,
            "truncated": False,
            "elapsed_ms": 2,
        }


class TestConfig:
    TESTING = True
    APP_ENV = "testing"
    SECRET_KEY = "test"
    MAX_CONTENT_LENGTH = 2 * 1024 * 1024
    MAX_TRANSCRIPT_CHARS = 100_000
    OPENROUTER_MODEL = "openai/gpt-5.4"
    OPENROUTER_EVALUATOR_MODEL = "google/gemini-2.5-flash"
    PIPELINE_FACTORY = FakePipeline
    ANALYTICS_FACTORY = FakeAnalytics
    SQL_WORKBENCH_FACTORY = FakeSQLWorkbench
    PRODUCT_OWNER_ACCESS_KEY = "owner-secret"
    DEMO_QUERY_ACCESS = True


def test_home_page_loads():
    client = create_app(TestConfig).test_client()

    response = client.get("/")

    assert response.status_code == 200
    assert b"privacy-first analytics pipeline" in response.data


def test_summarize_returns_pipeline_metrics():
    client = create_app(TestConfig).test_client()

    response = client.post(
        "/summarize",
        data={"transcript": "Speaker 1 called to discuss a vehicle repair update."},
    )

    assert response.status_code == 200
    assert response.json["call_id"] == "call-123"
    assert response.json["summary"] == SUMMARY
    assert response.json["action_items"] == [
        "[COMPANY]: Call the policyholder when repairs are complete"
    ]
    assert response.json["metrics"]["protected_pii"] == 3
    assert response.json["generation_model"] == "openai/gpt-5.4"
    assert response.json["evaluator_model"] == "google/gemini-2.5-flash"
    assert response.json["evaluation"]["overall_score"] == 91
    assert response.json["evaluation"]["verdict"] == "good"
    assert (
        response.json["product_owner_url"]
        == "/product-owner?key=owner-secret&call_id=call-123"
    )


def test_transcript_chat_returns_grounded_answer():
    client = create_app(TestConfig).test_client()

    response = client.post(
        "/api/calls/call-123/chat",
        json={"question": "What happens next?"},
    )

    assert response.status_code == 200
    assert response.json["answer"] == (
        "The company will call when repairs are complete."
    )


def test_non_text_upload_is_rejected():
    client = create_app(TestConfig).test_client()

    response = client.post(
        "/summarize",
        data={"file": (io.BytesIO(b"not text"), "transcript.pdf")},
    )

    assert response.status_code == 400
    assert response.json["error"] == "Only .txt transcript files are supported."


def test_unapproved_model_is_rejected():
    client = create_app(TestConfig).test_client()

    response = client.post(
        "/summarize",
        data={
            "transcript": "Speaker 1 called to discuss a vehicle repair update.",
            "generation_model": "unapproved/model",
        },
    )

    assert response.status_code == 400
    assert response.json["error"] == "Select a model from the approved model list."


def test_pii_mapping_requires_product_owner_key():
    client = create_app(TestConfig).test_client()

    denied = client.get("/api/calls/call-123/pii-mapping")
    allowed = client.get(
        "/api/calls/call-123/pii-mapping",
        headers={
            "X-Product-Owner-Key": "owner-secret",
            "X-Product-Owner-Id": "product-owner-1",
        },
    )

    assert denied.status_code == 403
    assert allowed.status_code == 200
    assert allowed.json["pii_mapping"][0]["actual_value"] == "Alex Smith"
    assert FakePipeline.audit_events[-1]["actor_id"] == "product-owner-1"


def test_demo_product_owner_page_uses_parameterized_key():
    client = create_app(TestConfig).test_client()

    denied = client.get("/product-owner?key=wrong&call_id=call-123")
    allowed = client.get("/product-owner?key=owner-secret&call_id=call-123")

    assert denied.status_code == 403
    assert allowed.status_code == 200
    assert b"Alex Smith" in allowed.data
    assert b"Agent Performance" in allowed.data
    assert b"Alex Smith requested an update." in allowed.data
    assert b"[CUSTOMER_ABC]" not in allowed.data


def test_product_owner_query_page_is_disabled_in_production():
    class ProductionDemoConfig(TestConfig):
        APP_ENV = "production"
        DEMO_QUERY_ACCESS = False
        OPENROUTER_API_KEY = "configured"
        PII_HASH_KEY = "hash"
        PII_ENCRYPTION_KEY = "encryption"
        PRODUCT_OWNER_ACCESS_KEY = "owner-secret"
        SECRET_KEY = "secure-secret"

    client = create_app(ProductionDemoConfig).test_client()

    assert client.get("/product-owner?key=owner-secret").status_code == 404


def test_crm_analytics_page_shows_operational_metrics():
    client = create_app(TestConfig).test_client()

    denied = client.get("/crm-analytics?key=wrong")
    allowed = client.get("/crm-analytics?key=owner-secret")

    assert denied.status_code == 403
    assert allowed.status_code == 200
    assert b"Agent leaderboard" in allowed.data
    assert b"Agent Jones" in allowed.data
    assert b"Average call length" in allowed.data
    assert b"4m 30s" in allowed.data
    assert b"Verification was incomplete." in allowed.data
    assert b"Model comparison" in allowed.data
    assert b"google/gemini-2.5-flash" in allowed.data


def test_sql_workbench_page_and_query_api_use_parameterized_key():
    client = create_app(TestConfig).test_client()

    denied = client.get("/sql-workbench?key=wrong")
    allowed = client.get("/sql-workbench?key=owner-secret")
    query = client.post(
        "/api/sql/query?key=owner-secret",
        json={"query": "SELECT call_id FROM refined_call_details"},
    )

    assert denied.status_code == 403
    assert allowed.status_code == 200
    assert b"refined_call_details" in allowed.data
    assert b"Raw transcripts and restricted identity mappings" in allowed.data
    assert query.status_code == 200
    assert query.json["rows"] == [["call-123"]]


def test_sql_workbench_is_disabled_in_production():
    class ProductionDemoConfig(TestConfig):
        APP_ENV = "production"
        DEMO_QUERY_ACCESS = False
        OPENROUTER_API_KEY = "configured"
        PII_HASH_KEY = "hash"
        PII_ENCRYPTION_KEY = "encryption"
        PRODUCT_OWNER_ACCESS_KEY = "owner-secret"
        SECRET_KEY = "secure-secret"

    client = create_app(ProductionDemoConfig).test_client()

    assert client.get("/sql-workbench?key=owner-secret").status_code == 404
    assert client.post("/api/sql/query?key=owner-secret", json={}).status_code == 404


def test_production_config_rejects_missing_security_keys():
    class InsecureProductionConfig(TestConfig):
        APP_ENV = "production"
        OPENROUTER_API_KEY = ""
        PII_HASH_KEY = ""
        PII_ENCRYPTION_KEY = ""
        PRODUCT_OWNER_ACCESS_KEY = ""
        SECRET_KEY = "development-only-change-me"

    try:
        create_app(InsecureProductionConfig)
    except RuntimeError as error:
        assert "Production configuration" in str(error)
    else:
        raise AssertionError("Insecure production configuration was accepted.")
