"""Flask application factory and routes."""

import logging
import hmac
from pathlib import Path

from flask import Flask, abort, jsonify, render_template, request, url_for

from src.ai_layers import AIServiceError, OpenRouterAI
from src.analytics import CRMAnalytics
from src.chat_guardrails import ChatGuardrailError
from src.config import Config
from src.example_library import ExampleLibrary
from src.model_catalog import model_options, validate_model
from src.pipeline import CallProcessingPipeline
from src.privacy import PrivacyService
from src.sql_workbench import QueryError, SQLWorkbench
from src.storage import LayeredStore
from src.summary_evaluation import evaluation_profiles, validate_profile
from src.validators import clean_transcript, extract_action_items, validate_summary

logging.basicConfig(level=logging.INFO)
DATASET_DIR = Path(__file__).resolve().parent.parent / "dataset" / "bb-hiring-call-summary"
EXAMPLES_DIR = DATASET_DIR / "examples"


def create_app(config: type[Config] = Config) -> Flask:
    app = Flask(
        __name__,
        template_folder="../templates",
        static_folder="../static",
    )
    app.config.from_object(config)
    _validate_runtime_config(app)

    @app.get("/")
    def index():
        analytics_url = None
        sql_workbench_url = None
        if app.config.get("DEMO_QUERY_ACCESS"):
            analytics_url = url_for(
                "crm_analytics",
                key=app.config["PRODUCT_OWNER_ACCESS_KEY"],
                _anchor="model-performance",
            )
            sql_workbench_url = url_for(
                "sql_workbench",
                key=app.config["PRODUCT_OWNER_ACCESS_KEY"],
            )
        return render_template(
            "index.html",
            samples=_sample_names(),
            analytics_url=analytics_url,
            sql_workbench_url=sql_workbench_url,
            model_options=model_options(),
            evaluation_profiles=evaluation_profiles(),
            default_generation_model=app.config["OPENROUTER_MODEL"],
            default_evaluator_model=app.config["OPENROUTER_EVALUATOR_MODEL"],
        )

    @app.get("/health")
    def health():
        data_root = Path(app.config["DATA_ROOT"])
        return jsonify(
            {
                "status": "ok",
                "storage_ready": data_root.exists() or data_root.parent.exists(),
                "model": app.config["OPENROUTER_MODEL"],
                "evaluator_model": app.config["OPENROUTER_EVALUATOR_MODEL"],
            }
        )

    @app.post("/summarize")
    def summarize():
        try:
            transcript = _read_transcript(app.config["MAX_TRANSCRIPT_CHARS"])
            generation_model = validate_model(
                request.form.get("generation_model", ""),
                app.config["OPENROUTER_MODEL"],
            )
            evaluator_model = validate_model(
                request.form.get("evaluator_model", ""),
                app.config["OPENROUTER_EVALUATOR_MODEL"],
            )
            evaluation_profile = validate_profile(
                request.form.get("evaluation_profile", "balanced")
            )
            pipeline = _make_pipeline(
                app,
                generation_model=generation_model,
                evaluator_model=evaluator_model,
            )
            uploaded_file = request.files.get("file")
            source_name = (
                uploaded_file.filename
                if uploaded_file and uploaded_file.filename
                else "pasted-transcript"
            )
            result = pipeline.process(
                transcript,
                source_name=source_name,
                evaluation_profile=evaluation_profile,
            )
            product_owner_url = None
            if app.config.get("DEMO_QUERY_ACCESS"):
                product_owner_url = url_for(
                    "product_owner",
                    key=app.config["PRODUCT_OWNER_ACCESS_KEY"],
                    call_id=result.call_id,
                )
            return jsonify(
                {
                    "call_id": result.call_id,
                    "summary": result.summary,
                    "action_items": extract_action_items(result.summary),
                    "character_count": result.character_count,
                    "valid": validate_summary(result.summary).is_valid,
                    "generation_model": result.generation_model,
                    "evaluator_model": result.evaluator_model,
                    "evaluation": result.evaluation,
                    "metrics": {
                        "participants": result.participant_count,
                        "topics": result.topic_count,
                        "findings": result.finding_count,
                        "protected_pii": result.pii_entity_count,
                    },
                    "product_owner_url": product_owner_url,
                }
            )
        except ValueError as error:
            return jsonify({"error": str(error)}), 400
        except AIServiceError as error:
            app.logger.warning("AI pipeline failed: %s", error)
            return jsonify({"error": str(error)}), 502

    @app.get("/samples/<name>")
    def sample(name: str):
        if name not in _sample_names():
            return jsonify({"error": "Sample transcript not found."}), 404
        path = DATASET_DIR / "to-summarise" / name
        return jsonify({"transcript": path.read_text(encoding="utf-8")})

    @app.post("/api/calls/<call_id>/chat")
    def call_chat(call_id: str):
        payload = request.get_json(silent=True) or {}
        try:
            answer = _make_pipeline(app).answer_question(
                call_id,
                payload.get("question", ""),
            )
            return jsonify({"call_id": call_id, "answer": answer})
        except ChatGuardrailError as error:
            return jsonify({"error": str(error)}), 400
        except AIServiceError as error:
            app.logger.warning("Transcript chat failed: %s", error)
            return jsonify({"error": str(error)}), 502

    @app.get("/api/calls/<call_id>/pii-mapping")
    def pii_mapping(call_id: str):
        configured_key = app.config.get("PRODUCT_OWNER_ACCESS_KEY", "")
        provided_key = request.headers.get("X-Product-Owner-Key", "")
        if not configured_key or not hmac.compare_digest(configured_key, provided_key):
            return jsonify({"error": "Product-owner access is required."}), 403

        pipeline = _make_pipeline(app)
        records = pipeline.privileged_pii_view(call_id)
        if not records:
            return jsonify({"error": "Call or PII mapping not found."}), 404
        pipeline.audit_pii_access(
            call_id=call_id,
            actor_id=request.headers.get("X-Product-Owner-Id", "unspecified"),
            record_count=len(records),
        )
        return jsonify({"call_id": call_id, "pii_mapping": records})

    @app.get("/product-owner")
    def product_owner():
        if not app.config.get("DEMO_QUERY_ACCESS"):
            abort(404)
        if not _valid_product_owner_key(app, request.args.get("key", "")):
            return render_template(
                "product_owner.html",
                authorized=False,
                calls=[],
                selected_call_id="",
                call_data={},
                demo_key="",
            ), 403

        pipeline = _make_pipeline(app)
        calls = pipeline.list_processed_calls()
        selected_call_id = request.args.get("call_id", "").strip()
        call_data = {}
        if selected_call_id:
            call_data = pipeline.product_owner_view(selected_call_id)
            if not any(call_data.values()):
                return render_template(
                    "product_owner.html",
                    authorized=True,
                    calls=calls,
                    selected_call_id=selected_call_id,
                    call_data={},
                    demo_key=request.args["key"],
                    not_found=True,
                ), 404
            pipeline.audit_pii_access(
                call_id=selected_call_id,
                actor_id="demo-product-owner",
                record_count=len(call_data.get("pii_mapping", [])),
            )

        return render_template(
            "product_owner.html",
            authorized=True,
            calls=calls,
            selected_call_id=selected_call_id,
            call_data=call_data,
            demo_key=request.args["key"],
            not_found=False,
        )

    @app.get("/crm-analytics")
    def crm_analytics():
        if not app.config.get("DEMO_QUERY_ACCESS"):
            abort(404)
        if not _valid_product_owner_key(app, request.args.get("key", "")):
            return render_template(
                "crm_analytics.html",
                authorized=False,
                analytics={},
                demo_key="",
            ), 403

        analytics = _make_analytics(app).dashboard()
        return render_template(
            "crm_analytics.html",
            authorized=True,
            analytics=analytics,
            demo_key=request.args["key"],
        )

    @app.get("/sql-workbench")
    def sql_workbench():
        if not app.config.get("DEMO_QUERY_ACCESS"):
            abort(404)
        if not _valid_product_owner_key(app, request.args.get("key", "")):
            return render_template(
                "sql_workbench.html",
                authorized=False,
                catalog=[],
                demo_key="",
            ), 403

        workbench = _make_sql_workbench(app)
        return render_template(
            "sql_workbench.html",
            authorized=True,
            catalog=workbench.catalog(),
            demo_key=request.args["key"],
        )

    @app.post("/api/sql/query")
    def run_sql_query():
        if not app.config.get("DEMO_QUERY_ACCESS"):
            abort(404)
        if not _valid_product_owner_key(app, request.args.get("key", "")):
            return jsonify({"error": "SQL workbench access is required."}), 403

        payload = request.get_json(silent=True) or {}
        try:
            return jsonify(_make_sql_workbench(app).execute(payload.get("query", "")))
        except QueryError as error:
            return jsonify({"error": str(error)}), 400

    @app.errorhandler(413)
    def file_too_large(_error):
        return jsonify({"error": "The uploaded file must be smaller than 2 MB."}), 413

    return app


def _read_transcript(max_chars: int) -> str:
    uploaded_file = request.files.get("file")
    pasted_text = request.form.get("transcript", "")

    if uploaded_file and uploaded_file.filename:
        if not uploaded_file.filename.lower().endswith(".txt"):
            raise ValueError("Only .txt transcript files are supported.")
        try:
            pasted_text = uploaded_file.read().decode("utf-8")
        except UnicodeDecodeError as error:
            raise ValueError("The transcript file must use UTF-8 encoding.") from error

    transcript = clean_transcript(pasted_text)
    if len(transcript) > max_chars:
        raise ValueError(f"The transcript must be {max_chars:,} characters or fewer.")
    return transcript


def _make_pipeline(
    app: Flask,
    generation_model: str | None = None,
    evaluator_model: str | None = None,
) -> CallProcessingPipeline:
    factory = app.config.get("PIPELINE_FACTORY")
    if factory:
        return factory()

    ai = OpenRouterAI(
        api_key=app.config.get("OPENROUTER_API_KEY", ""),
        model=generation_model or app.config["OPENROUTER_MODEL"],
        base_url=app.config["OPENROUTER_BASE_URL"],
    )
    evaluator = OpenRouterAI(
        api_key=app.config.get("OPENROUTER_API_KEY", ""),
        model=evaluator_model or app.config["OPENROUTER_EVALUATOR_MODEL"],
        base_url=app.config["OPENROUTER_BASE_URL"],
    )
    privacy = PrivacyService(
        hash_key=app.config["PII_HASH_KEY"],
        encryption_key=app.config["PII_ENCRYPTION_KEY"],
    )
    store = LayeredStore(Path(app.config["DATA_ROOT"]))
    return CallProcessingPipeline(
        ai=ai,
        privacy=privacy,
        store=store,
        examples=ExampleLibrary(EXAMPLES_DIR),
        evaluator=evaluator,
    )


def _make_analytics(app: Flask) -> CRMAnalytics:
    factory = app.config.get("ANALYTICS_FACTORY")
    if factory:
        return factory()
    privacy = PrivacyService(
        hash_key=app.config["PII_HASH_KEY"],
        encryption_key=app.config["PII_ENCRYPTION_KEY"],
    )
    store = LayeredStore(Path(app.config["DATA_ROOT"]))
    return CRMAnalytics(store=store, privacy=privacy)


def _make_sql_workbench(app: Flask) -> SQLWorkbench:
    factory = app.config.get("SQL_WORKBENCH_FACTORY")
    if factory:
        return factory()
    return SQLWorkbench(store=LayeredStore(Path(app.config["DATA_ROOT"])))


def _sample_names() -> list[str]:
    sample_dir = DATASET_DIR / "to-summarise"
    return sorted(
        (path.name for path in sample_dir.glob("*-transcript.txt")),
        key=lambda name: int(name.split("-", maxsplit=1)[0]),
    )


def _validate_runtime_config(app: Flask) -> None:
    if app.config.get("APP_ENV") != "production":
        return

    required = (
        "OPENROUTER_API_KEY",
        "PII_HASH_KEY",
        "PII_ENCRYPTION_KEY",
        "PRODUCT_OWNER_ACCESS_KEY",
    )
    missing = [name for name in required if not app.config.get(name)]
    if app.config.get("SECRET_KEY") == "development-only-change-me":
        missing.append("SECRET_KEY")
    if missing:
        raise RuntimeError(
            "Production configuration is missing secure values for: "
            + ", ".join(sorted(set(missing)))
        )


def _valid_product_owner_key(app: Flask, provided_key: str) -> bool:
    configured_key = app.config.get("PRODUCT_OWNER_ACCESS_KEY", "")
    return bool(
        configured_key
        and provided_key
        and hmac.compare_digest(configured_key, provided_key)
    )
