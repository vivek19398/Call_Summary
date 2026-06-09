"""Production-oriented privacy-first call processing pipeline."""

import hashlib
import json
import re
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from src.ai_layers import OpenRouterAI
from src.chat_guardrails import (
    ChatGuardrailError,
    redact_question,
    sanitize_answer,
    validate_question,
)
from src.example_library import ExampleLibrary
from src.privacy import PIIEntity, PrivacyService
from src.storage import LayeredStore
from src.summary_evaluation import (
    normalize_evaluation,
    profile_prompt,
    validate_profile,
)
from src.transcript_parser import ParsedTranscript, parse_transcript
from src.validators import validate_summary


@dataclass(frozen=True)
class PipelineResult:
    call_id: str
    summary: str
    character_count: int
    participant_count: int
    topic_count: int
    finding_count: int
    pii_entity_count: int
    generation_model: str
    evaluator_model: str
    evaluation: dict[str, Any]


class CallProcessingPipeline:
    def __init__(
        self,
        ai: OpenRouterAI,
        privacy: PrivacyService,
        store: LayeredStore,
        examples: ExampleLibrary | None = None,
        evaluator: OpenRouterAI | None = None,
    ) -> None:
        self.ai = ai
        self.evaluator = evaluator or ai
        self.privacy = privacy
        self.store = store
        self.examples = examples

    def process(
        self,
        transcript: str,
        source_name: str = "pasted-transcript",
        evaluation_profile: str = "balanced",
    ) -> PipelineResult:
        evaluation_profile = validate_profile(evaluation_profile)
        parsed = parse_transcript(transcript)
        extraction = self.ai.extract(transcript)
        call_id = _call_id(parsed, extraction, transcript)
        ingested_at = datetime.now(UTC).isoformat()
        content_sha256 = hashlib.sha256(transcript.encode("utf-8")).hexdigest()

        self.store.upsert(
            "raw",
            "calls",
            [
                {
                    "raw_record_id": f"{call_id}:{content_sha256}",
                    "call_id": call_id,
                    "source_name": source_name,
                    "ingested_at": ingested_at,
                    "content_sha256": content_sha256,
                    "transcript_ciphertext": self.privacy.encrypt(transcript),
                    "metadata": parsed.metadata,
                }
            ],
        )

        entities = self.privacy.detect(transcript, extraction.get("pii_entities"))
        participant_rows, participant_entities, speaker_tokens = self._participants(
            call_id,
            extraction.get("participants", []),
            parsed,
        )
        all_entities = _merge_entities(entities + participant_entities)
        content_rows, mapping_rows = self._content(
            call_id,
            parsed,
            all_entities,
            speaker_tokens,
        )
        mapped_hashes = {row["entity_hash"] for row in mapping_rows}
        for entity in all_entities:
            mapping = self.privacy.mapping_record(entity)
            if mapping["entity_hash"] not in mapped_hashes:
                mapping_rows.append({"call_id": call_id, **mapping})
                mapped_hashes.add(mapping["entity_hash"])
        topic_rows = self._topics(call_id, extraction.get("topics", []))
        call_details = _safe_call_metadata(
            call_id,
            parsed,
            extraction.get("call", {}),
        )

        self.store.replace_call(
            "refined",
            "call_details",
            call_id,
            [call_details],
        )
        self.store.replace_call(
            "refined",
            "participant_details",
            call_id,
            participant_rows,
        )
        self.store.replace_call("refined", "topics", call_id, topic_rows)
        self.store.replace_call("refined", "content", call_id, content_rows)
        self.store.replace_call(
            "restricted",
            "pii_mapping",
            call_id,
            mapping_rows,
        )

        refined_payload = {
            "call": call_details,
            "participants": participant_rows,
            "topics": topic_rows,
            "content": content_rows,
        }
        with ThreadPoolExecutor(max_workers=2) as executor:
            analysis_future = executor.submit(self.ai.analyze, refined_payload)
            summary_future = executor.submit(self.ai.summarize, refined_payload)
            analysis = analysis_future.result()
            summary = summary_future.result()

        finding_rows = self._findings(call_id, analysis.get("findings", []))
        if mapping_rows and not any(
            row["category"] == "pii_exposure" for row in finding_rows
        ):
            entity_types = sorted({row["entity_type"] for row in mapping_rows})
            finding_rows.append(
                {
                    "call_id": call_id,
                    "finding_id": f"{call_id}-finding-pii",
                    "category": "pii_exposure",
                    "severity": "low",
                    "speaker_id": "Multiple",
                    "evidence": (
                        f"{len(mapping_rows)} protected PII values were tokenised: "
                        + ", ".join(entity_types)
                    ),
                    "recommended_action": (
                        "Keep analytics access pseudonymised and restrict "
                        "re-identification to authorised product owners."
                    ),
                }
            )
        performance_rows = self._performance(
            call_id,
            analysis.get("agent_performance", []),
        )
        self.store.replace_call("analysis", "findings", call_id, finding_rows)
        self.store.replace_call(
            "analysis",
            "agent_performance",
            call_id,
            performance_rows,
        )

        validation = validate_summary(summary)
        evaluation_guidance = (
            self.examples.guidance_for_evaluation(summary)
            if self.examples
            else "Apply the evaluation rubric without external examples."
        )
        raw_evaluation = self.evaluator.evaluate_summary(
            refined_payload,
            summary,
            evaluation_guidance,
            profile_prompt(evaluation_profile),
        )
        evaluation = normalize_evaluation(
            raw_evaluation,
            evaluation_profile,
            validation.is_valid,
        )
        generation_model = _model_name(self.ai)
        evaluator_model = _model_name(self.evaluator)
        summary_hash = hashlib.sha256(summary.encode("utf-8")).hexdigest()
        evaluation_id = str(
            uuid.uuid5(
                uuid.NAMESPACE_URL,
                (
                    f"brightbeam:evaluation:{call_id}:{generation_model}:"
                    f"{evaluator_model}:{evaluation_profile}:{summary_hash}"
                ),
            )
        )

        self.store.upsert(
            "summary",
            "call_summaries",
            [
                {
                    "call_id": call_id,
                    "generated_at": datetime.now(UTC).isoformat(),
                    "summary": summary,
                    "character_count": validation.character_count,
                    "is_valid": validation.is_valid,
                    "generation_model": generation_model,
                    "evaluator_model": evaluator_model,
                    "evaluation_profile": evaluation_profile,
                    "evaluation_score": evaluation["overall_score"],
                    "evaluation_verdict": evaluation["verdict"],
                }
            ],
        )
        self.store.upsert(
            "analysis",
            "summary_evaluations",
            [
                {
                    "evaluation_id": evaluation_id,
                    "call_id": call_id,
                    "evaluated_at": datetime.now(UTC).isoformat(),
                    "generation_model": generation_model,
                    "evaluator_model": evaluator_model,
                    "evaluation_profile": evaluation_profile,
                    "summary_sha256": summary_hash,
                    "summary": summary,
                    "overall_score": evaluation["overall_score"],
                    "verdict": evaluation["verdict"],
                    "llm_verdict": evaluation["llm_verdict"],
                    "confidence": evaluation["confidence"],
                    **{
                        f"{name}_score": item["score"]
                        for name, item in evaluation["criteria"].items()
                    },
                    "criteria": evaluation["criteria"],
                    "strengths": evaluation["strengths"],
                    "issues": evaluation["issues"],
                    "recommended_improvements": evaluation[
                        "recommended_improvements"
                    ],
                }
            ],
        )

        return PipelineResult(
            call_id=call_id,
            summary=summary,
            character_count=validation.character_count,
            participant_count=len(participant_rows),
            topic_count=len(topic_rows),
            finding_count=len(finding_rows),
            pii_entity_count=len(mapping_rows),
            generation_model=generation_model,
            evaluator_model=evaluator_model,
            evaluation=evaluation,
        )

    def answer_question(self, call_id: str, question: str) -> str:
        safe_question = validate_question(question)
        refined_payload = self._refined_payload(call_id)
        if not any(refined_payload.values()):
            raise ChatGuardrailError("The processed call could not be found.")

        known_entities = [
            PIIEntity(
                row["entity_type"],
                row["actual_value"],
                "chat_guardrail",
            )
            for row in self.privileged_pii_view(call_id)
        ]
        safe_question = redact_question(
            safe_question,
            self.privacy,
            known_entities,
        )
        guidance = (
            self.examples.guidance_for_question(safe_question)
            if self.examples
            else "Answer concisely and do not introduce unsupported facts."
        )
        answer = self.ai.answer_question(
            refined_payload,
            safe_question,
            guidance,
        )
        return sanitize_answer(answer, self.privacy)

    def privileged_pii_view(self, call_id: str) -> list[dict[str, str]]:
        rows = self.store.records_for_call("restricted", "pii_mapping", call_id)
        return [
            {
                "call_id": row["call_id"],
                "entity_type": row["entity_type"],
                "entity_hash": row["entity_hash"],
                "token": row["token"],
                "actual_value": self.privacy.decrypt(row["encrypted_value"]),
                "detection_source": row["detection_source"],
            }
            for row in rows
        ]

    def audit_pii_access(self, call_id: str, actor_id: str, record_count: int) -> None:
        self.store.upsert(
            "restricted",
            "access_audit",
            [
                {
                    "access_id": str(uuid.uuid4()),
                    "call_id": call_id,
                    "accessed_at": datetime.now(UTC).isoformat(),
                    "actor_id": actor_id,
                    "action": "read_pii_mapping",
                    "record_count": record_count,
                }
            ],
        )

    def list_processed_calls(self) -> list[dict[str, Any]]:
        frame = self.store.read("summary", "call_summaries")
        if frame.empty:
            return []
        columns = [
            column
            for column in ("call_id", "generated_at", "character_count", "is_valid")
            if column in frame
        ]
        records = frame[columns].sort_values("generated_at", ascending=False)
        return records.to_dict(orient="records")

    def product_owner_view(self, call_id: str) -> dict[str, Any]:
        pii_mapping = self.privileged_pii_view(call_id)
        token_values = {
            row["token"]: row["actual_value"]
            for row in pii_mapping
        }
        hash_values = {
            row["entity_hash"][:10].upper(): row["actual_value"]
            for row in pii_mapping
        }
        pseudonym_pattern = re.compile(r"\[[A-Z0-9_]+_([A-F0-9]{10})\]")

        def resolve_value(value: Any) -> Any:
            if isinstance(value, list):
                return [resolve_value(item) for item in value]
            if isinstance(value, dict):
                return {
                    key: resolve_value(item)
                    for key, item in value.items()
                }
            if not isinstance(value, str):
                return value

            resolved = value
            for token, actual_value in token_values.items():
                resolved = resolved.replace(token, actual_value)
            return pseudonym_pattern.sub(
                lambda match: hash_values.get(match.group(1), match.group(0)),
                resolved,
            )

        stored_view = {
            "summary": self.store.records_for_call(
                "summary",
                "call_summaries",
                call_id,
            ),
            "participants": self.store.records_for_call(
                "refined",
                "participant_details",
                call_id,
            ),
            "call_details": self.store.records_for_call(
                "refined",
                "call_details",
                call_id,
            ),
            "topics": self.store.records_for_call(
                "refined",
                "topics",
                call_id,
            ),
            "content": self.store.records_for_call(
                "refined",
                "content",
                call_id,
            ),
            "findings": self.store.records_for_call(
                "analysis",
                "findings",
                call_id,
            ),
            "agent_performance": self.store.records_for_call(
                "analysis",
                "agent_performance",
                call_id,
            ),
            "summary_evaluations": self.store.records_for_call(
                "analysis",
                "summary_evaluations",
                call_id,
            ),
            "pii_mapping": [
                {
                    "entity_type": row["entity_type"],
                    "actual_value": row["actual_value"],
                    "detection_source": row["detection_source"],
                }
                for row in pii_mapping
            ],
        }
        return {
            key: rows if key == "pii_mapping" else resolve_value(rows)
            for key, rows in stored_view.items()
        }

    def _refined_payload(self, call_id: str) -> dict[str, list[dict]]:
        return {
            "call": self.store.records_for_call(
                "refined",
                "call_details",
                call_id,
            ),
            "participants": self.store.records_for_call(
                "refined",
                "participant_details",
                call_id,
            ),
            "topics": self.store.records_for_call(
                "refined",
                "topics",
                call_id,
            ),
            "content": self.store.records_for_call(
                "refined",
                "content",
                call_id,
            ),
            "summary": self.store.records_for_call(
                "summary",
                "call_summaries",
                call_id,
            ),
        }

    def _participants(
        self,
        call_id: str,
        extracted: list[dict],
        parsed: ParsedTranscript,
    ) -> tuple[list[dict], list[PIIEntity], dict[str, str]]:
        participant_rows: list[dict] = []
        entities: list[PIIEntity] = []
        speaker_tokens: dict[str, str] = {}
        candidates = extracted or _fallback_participants(parsed)

        for index, participant in enumerate(candidates, start=1):
            speaker = str(participant.get("speaker", "Unknown")).strip()
            name = str(participant.get("name", speaker)).strip()
            role = str(participant.get("role", "unknown")).strip().lower()
            organization = str(participant.get("organization", "Unknown")).strip()
            identity_value = name if name.casefold() not in {"unknown", "unavailable"} else speaker
            participant_id, _ = self.privacy.token_for(role or "participant", identity_value)
            speaker_tokens[speaker.casefold()] = participant_id

            if identity_value.casefold() not in {"unknown", "unavailable"}:
                entities.append(PIIEntity("NAME", identity_value, "participant"))
                name_parts = re.findall(r"[A-Za-zÀ-ÖØ-öø-ÿ'-]+", identity_value)
                if len(name_parts) > 1:
                    for name_part in name_parts:
                        if len(name_part) >= 3:
                            entities.append(
                                PIIEntity("NAME", name_part, "participant_alias")
                            )
            if organization.casefold() not in {"unknown", "unavailable", "none"}:
                entities.append(PIIEntity("ORGANIZATION", organization, "participant"))

            participant_rows.append(
                {
                    "call_id": call_id,
                    "participant_id": participant_id,
                    "participant_role": role or "unknown",
                    "relationship_to_claim": participant.get("relationship", "Unknown"),
                    "organization_token": (
                        self.privacy.token_for("ORGANIZATION", organization)[0]
                        if organization.casefold() not in {"unknown", "unavailable", "none"}
                        else "Unknown"
                    ),
                    "is_agent": role == "agent",
                    "source_speaker_label_hash": hashlib.sha256(
                        speaker.casefold().encode("utf-8")
                    ).hexdigest(),
                    "participant_sequence": index,
                }
            )
        return participant_rows, entities, speaker_tokens

    def _content(
        self,
        call_id: str,
        parsed: ParsedTranscript,
        entities: list[PIIEntity],
        speaker_tokens: dict[str, str],
    ) -> tuple[list[dict], list[dict]]:
        rows: list[dict] = []
        mappings: dict[str, dict] = {}

        for utterance in parsed.utterances:
            redacted, utterance_mappings = self.privacy.redact(utterance.text, entities)
            for mapping in utterance_mappings:
                mappings[mapping["entity_hash"]] = {
                    "call_id": call_id,
                    **mapping,
                }

            speaker_id = speaker_tokens.get(utterance.speaker.casefold())
            if not speaker_id:
                speaker_id, speaker_hash = self.privacy.token_for(
                    utterance.participant_type or "participant",
                    utterance.speaker,
                )
                if utterance.speaker.casefold() not in {"unknown", "unavailable"}:
                    mappings[speaker_hash] = {
                        "call_id": call_id,
                        "entity_type": "SPEAKER_LABEL",
                        "entity_hash": speaker_hash,
                        "token": speaker_id,
                        "encrypted_value": self.privacy.encrypt(utterance.speaker),
                        "detection_source": "transcript",
                    }

            rows.append(
                {
                    "call_id": call_id,
                    "content_id": f"{call_id}-{utterance.sequence:05d}",
                    "sequence": utterance.sequence,
                    "timestamp": utterance.timestamp,
                    "participant_id": speaker_id,
                    "participant_type": utterance.participant_type,
                    "redacted_content": redacted,
                    "pii_token_count": len(utterance_mappings),
                }
            )

        return rows, list(mappings.values())

    @staticmethod
    def _topics(call_id: str, topics: list[dict]) -> list[dict]:
        return [
            {
                "call_id": call_id,
                "topic_id": f"{call_id}-topic-{index:03d}",
                "topic": topic.get("topic", "Unknown"),
                "subtopic": topic.get("subtopic", "Unknown"),
                "sentiment": topic.get("sentiment", "neutral"),
                "outcome": topic.get("outcome", "unknown"),
            }
            for index, topic in enumerate(topics, start=1)
        ]

    @staticmethod
    def _findings(call_id: str, findings: list[dict]) -> list[dict]:
        rows = []
        for index, finding in enumerate(findings, start=1):
            if _is_routine_verification_finding(finding):
                continue
            rows.append(
                {
                "call_id": call_id,
                "finding_id": f"{call_id}-finding-{index:03d}",
                "category": finding.get("category", "process_risk"),
                "severity": finding.get("severity", "low"),
                "speaker_id": finding.get("speaker_id", "Unknown"),
                "evidence": finding.get("evidence", ""),
                "recommended_action": finding.get("recommended_action", ""),
                }
            )
        return rows

    @staticmethod
    def _performance(call_id: str, metrics: list[dict]) -> list[dict]:
        rows = []
        for metric in metrics:
            rows.append(
                {
                    "call_id": call_id,
                    "agent_id": metric.get("agent_id", "Unknown"),
                    "empathy_score": _score(metric.get("empathy_score")),
                    "clarity_score": _score(metric.get("clarity_score")),
                    "compliance_score": _score(metric.get("compliance_score")),
                    "resolution_score": _score(metric.get("resolution_score")),
                    "strengths": metric.get("strengths", []),
                    "coaching_opportunities": metric.get(
                        "coaching_opportunities",
                        [],
                    ),
                }
            )
        return rows


def _call_id(parsed: ParsedTranscript, extraction: dict, transcript: str) -> str:
    interaction_id = str(
        extraction.get("call", {}).get("interaction_id")
        or parsed.metadata.get("interaction_id")
        or ""
    ).strip()
    seed = interaction_id or hashlib.sha256(transcript.encode("utf-8")).hexdigest()
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"brightbeam:{seed}"))


def _safe_call_metadata(
    call_id: str,
    parsed: ParsedTranscript,
    extracted: dict,
) -> dict[str, Any]:
    duration_seconds = extracted.get("duration_seconds")
    if not duration_seconds:
        duration_seconds = _duration_seconds(
            parsed.metadata.get("transcript_duration", "")
        )
    return {
        "call_id": call_id,
        "direction": extracted.get(
            "direction",
            parsed.metadata.get("direction", "unknown"),
        ),
        "start_time": extracted.get(
            "start_time",
            parsed.metadata.get("transcript_start_time", ""),
        ),
        "end_time": extracted.get(
            "end_time",
            parsed.metadata.get("transcript_end_time", ""),
        ),
        "duration_seconds": duration_seconds or 0,
        "language": extracted.get("language", "English"),
    }


def _fallback_participants(parsed: ParsedTranscript) -> list[dict]:
    speakers: dict[str, str] = {}
    for utterance in parsed.utterances:
        speakers.setdefault(utterance.speaker, utterance.participant_type)
    return [
        {
            "speaker": speaker,
            "name": speaker,
            "role": "agent" if kind.casefold() == "internal" else "unknown",
            "relationship": "Unknown",
            "organization": "Unknown",
        }
        for speaker, kind in speakers.items()
    ]


def _merge_entities(entities: list[PIIEntity]) -> list[PIIEntity]:
    unique: dict[tuple[str, str], PIIEntity] = {}
    for entity in entities:
        unique[(entity.entity_type, entity.value.casefold())] = entity
    return sorted(unique.values(), key=lambda item: len(item.value), reverse=True)


def _score(value: Any) -> int:
    try:
        return max(0, min(100, int(value)))
    except (TypeError, ValueError):
        return 0


def _duration_seconds(value: str) -> int:
    parts = value.strip().split(":")
    try:
        numbers = [int(part) for part in parts]
    except ValueError:
        return 0
    if len(numbers) == 2:
        minutes, seconds = numbers
        return minutes * 60 + seconds
    if len(numbers) == 3:
        hours, minutes, seconds = numbers
        return hours * 3600 + minutes * 60 + seconds
    return 0


def _is_routine_verification_finding(finding: dict[str, Any]) -> bool:
    category = str(finding.get("category", "")).lower()
    if category not in {"pii_exposure", "compliance", "process_risk"}:
        return False

    combined = " ".join(
        (
            str(finding.get("evidence", "")),
            str(finding.get("recommended_action", "")),
        )
    ).lower()
    verification_actions = (
        "identity verification",
        "confirm",
        "provided",
        "asked",
        "requested",
        "read back",
    )
    identity_fields = (
        "name",
        "email",
        "phone",
        "postcode",
        "date of birth",
        "address",
        "claim reference",
        "incident date",
    )
    risk_signals = (
        "before adequate verification",
        "before verification",
        "incomplete verification",
        "insufficient verification",
        "without verification",
        "authority to amend",
        "without authority",
        "bank detail",
        "iban",
        "card detail",
        "full payment detail",
        "insecure",
        "email subject",
        "disclosed claim",
        "disclosed payment",
        "approved amount",
        "excessive",
        "unnecessary collection",
        "use beyond",
    )
    return (
        any(signal in combined for signal in verification_actions)
        and any(signal in combined for signal in identity_fields)
        and not any(signal in combined for signal in risk_signals)
    )


def _model_name(ai: Any) -> str:
    return str(getattr(ai, "model", ai.__class__.__name__))
