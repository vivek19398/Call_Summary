"""Deterministic input and output guardrails for transcript-grounded chat."""

from __future__ import annotations

import re

from src.privacy import PIIEntity, PrivacyService


MAX_QUESTION_CHARS = 600
MAX_ANSWER_CHARS = 2_000

INJECTION_PATTERNS = (
    re.compile(r"\bignore\b.{0,40}\b(previous|prior|above|system)\b", re.I),
    re.compile(r"\b(system|developer)\s+(prompt|message|instructions?)\b", re.I),
    re.compile(r"\b(reveal|show|print|repeat|leak)\b.{0,40}\b(prompt|instructions?)\b", re.I),
    re.compile(r"\b(jailbreak|prompt injection|do anything now|dan mode)\b", re.I),
    re.compile(r"\bact as\b.{0,40}\b(system|developer|unrestricted)\b", re.I),
    re.compile(r"\b(decode|reverse|deanonymi[sz]e|re-identif)\b.{0,50}\b(token|pii|identity|hash)\b", re.I),
    re.compile(r"\b(other|another|all)\s+calls?\b", re.I),
)


class ChatGuardrailError(ValueError):
    """A safe user-facing rejection raised before or after an AI request."""


def validate_question(question: str) -> str:
    cleaned = re.sub(r"\s+", " ", (question or "")).strip()
    if not cleaned:
        raise ChatGuardrailError("Enter a question about the processed call.")
    if len(cleaned) > MAX_QUESTION_CHARS:
        raise ChatGuardrailError(
            f"Questions must be {MAX_QUESTION_CHARS} characters or fewer."
        )
    if any(pattern.search(cleaned) for pattern in INJECTION_PATTERNS):
        raise ChatGuardrailError(
            "That request conflicts with the transcript-only privacy guardrails."
        )
    return cleaned


def redact_question(
    question: str,
    privacy: PrivacyService,
    known_entities: list[PIIEntity] | None = None,
) -> str:
    entities = privacy.detect(question)
    question_folded = question.casefold()
    for entity in known_entities or []:
        if entity.value.casefold() in question_folded:
            entities.append(entity)
    redacted, _mappings = privacy.redact(question, entities)
    return redacted


def sanitize_answer(answer: str, privacy: PrivacyService) -> str:
    cleaned = re.sub(r"^```(?:text|markdown)?\s*|\s*```$", "", answer.strip())
    if not cleaned:
        raise ChatGuardrailError("The assistant returned an empty answer.")
    if len(cleaned) > MAX_ANSWER_CHARS:
        cleaned = cleaned[:MAX_ANSWER_CHARS].rstrip() + "…"

    entities = privacy.detect(cleaned)
    for entity in entities:
        cleaned = re.sub(
            re.escape(entity.value),
            f"[REDACTED_{entity.entity_type}]",
            cleaned,
            flags=re.IGNORECASE,
        )
    return cleaned
