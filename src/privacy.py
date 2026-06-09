"""PII detection, pseudonymisation, and encrypted mapping support."""

import base64
import hashlib
import hmac
import re
from dataclasses import dataclass

from cryptography.fernet import Fernet


@dataclass(frozen=True)
class PIIEntity:
    entity_type: str
    value: str
    source: str = "deterministic"


PATTERNS = {
    "EMAIL": re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.I),
    "PHONE": re.compile(r"(?<![A-Z0-9-])(?:\+?\d[\d ()-]{7,}\d)(?![A-Z0-9-])", re.I),
    "IBAN": re.compile(r"\b[A-Z]{2}\d{2}(?:\s?[A-Z0-9]){11,30}\b", re.I),
    "POSTCODE": re.compile(
        r"\b(?:[A-Z]{1,2}\d[A-Z\d]?\s*\d[A-Z]{2}|[A-Z]\d{2}\s*[A-Z0-9]{4})\b",
        re.I,
    ),
    "CLAIM_REFERENCE": re.compile(
        r"\b(?=[A-Z0-9-]{6,}\b)(?=[A-Z0-9-]*\d)[A-Z]{1,5}-?[A-Z0-9-]*\d[A-Z0-9-]*\b",
        re.I,
    ),
}


class PrivacyService:
    def __init__(self, hash_key: str, encryption_key: str) -> None:
        if not hash_key:
            raise ValueError("PII_HASH_KEY must be configured.")
        if not encryption_key:
            raise ValueError("PII_ENCRYPTION_KEY must be configured.")
        self._hash_key = hash_key.encode("utf-8")
        self._fernet = Fernet(_normalise_fernet_key(encryption_key))

    def detect(self, text: str, ai_entities: list[dict] | None = None) -> list[PIIEntity]:
        entities: dict[tuple[str, str], PIIEntity] = {}
        for entity_type, pattern in PATTERNS.items():
            for match in pattern.finditer(text):
                value = match.group(0).strip()
                if entity_type == "PHONE" and not _valid_phone(value):
                    continue
                entities[(entity_type, value.casefold())] = PIIEntity(entity_type, value)

        for item in ai_entities or []:
            entity_type = str(item.get("type", "OTHER")).strip().upper()
            value = str(item.get("value", "")).strip()
            if (
                value
                and value.casefold() not in {"unknown", "unavailable", "none"}
                and value.casefold() in text.casefold()
                and (entity_type != "PHONE" or _valid_phone(value))
                and (
                    entity_type != "PHONE"
                    or not _is_embedded_in_claim_reference(text, value)
                )
            ):
                entities[(entity_type, value.casefold())] = PIIEntity(
                    entity_type,
                    value,
                    source="ai",
                )

        return sorted(entities.values(), key=lambda entity: len(entity.value), reverse=True)

    def token_for(self, entity_type: str, value: str) -> tuple[str, str]:
        digest = hmac.new(
            self._hash_key,
            value.strip().casefold().encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        prefix = re.sub(r"[^A-Z0-9]+", "_", entity_type.upper()).strip("_")
        return f"[{prefix}_{digest[:10].upper()}]", digest

    def redact(
        self,
        text: str,
        entities: list[PIIEntity],
    ) -> tuple[str, list[dict[str, str]]]:
        redacted = text
        mappings: list[dict[str, str]] = []

        for entity in entities:
            token, digest = self.token_for(entity.entity_type, entity.value)
            if entity.source == "participant_alias":
                pattern = re.compile(
                    rf"(?<![\w'-]){re.escape(entity.value)}(?![\w'-])",
                    re.IGNORECASE,
                )
            else:
                pattern = re.compile(re.escape(entity.value), re.IGNORECASE)
            if not pattern.search(redacted):
                continue
            redacted = pattern.sub(token, redacted)
            mappings.append(self.mapping_record(entity, token, digest))
        return redacted, mappings

    def mapping_record(
        self,
        entity: PIIEntity,
        token: str | None = None,
        digest: str | None = None,
    ) -> dict[str, str]:
        if token is None or digest is None:
            token, digest = self.token_for(entity.entity_type, entity.value)
        return {
            "entity_type": entity.entity_type,
            "entity_hash": digest,
            "token": token,
            "encrypted_value": self.encrypt(entity.value),
            "detection_source": entity.source,
        }

    def encrypt(self, value: str) -> str:
        return self._fernet.encrypt(value.encode("utf-8")).decode("ascii")

    def decrypt(self, value: str) -> str:
        return self._fernet.decrypt(value.encode("ascii")).decode("utf-8")


def _normalise_fernet_key(value: str) -> bytes:
    raw = value.encode("ascii")
    try:
        Fernet(raw)
        return raw
    except ValueError:
        digest = hashlib.sha256(raw).digest()
        return base64.urlsafe_b64encode(digest)


def _valid_phone(value: str) -> bool:
    digits = re.sub(r"\D", "", value)
    if not 9 <= len(digits) <= 15:
        return False
    if re.match(r"^\d{4}-\d{2}-\d{2}", value):
        return False
    return True


def _is_embedded_in_claim_reference(text: str, value: str) -> bool:
    return any(
        value.casefold() in match.group(0).casefold()
        for match in PATTERNS["CLAIM_REFERENCE"].finditer(text)
    )
