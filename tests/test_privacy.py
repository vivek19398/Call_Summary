from src.privacy import PIIEntity, PrivacyService


def test_redaction_is_stable_and_mapping_is_encrypted():
    privacy = PrivacyService(
        hash_key="hash-secret",
        encryption_key="encryption-secret",
    )
    entities = [
        PIIEntity("NAME", "Alex Smith", "ai"),
        PIIEntity("EMAIL", "alex@example.com"),
    ]

    redacted, mappings = privacy.redact(
        "Alex Smith can be reached at alex@example.com.",
        entities,
    )

    assert "Alex Smith" not in redacted
    assert "alex@example.com" not in redacted
    assert "[NAME_" in redacted
    assert privacy.decrypt(mappings[0]["encrypted_value"]) in {
        "Alex Smith",
        "alex@example.com",
    }
    assert mappings[0]["encrypted_value"] not in redacted


def test_deterministic_detection_finds_common_insurance_pii():
    privacy = PrivacyService("hash-secret", "encryption-secret")

    entities = privacy.detect(
        "Claim PI-2024-78432 belongs to alex@example.com in postcode BT7 3GH."
    )
    types = {entity.entity_type for entity in entities}

    assert {"CLAIM_REFERENCE", "EMAIL", "POSTCODE"} <= types


def test_ai_entities_must_be_grounded_in_transcript():
    privacy = PrivacyService("hash-secret", "encryption-secret")

    entities = privacy.detect(
        "The caller discussed a claim.",
        [
            {"type": "NAME", "value": "Invented Person"},
            {"type": "OTHER", "value": "claim"},
        ],
    )

    assert {entity.value for entity in entities} == {"claim"}


def test_phone_detection_ignores_claim_numbers_and_iso_timestamps():
    privacy = PrivacyService("hash-secret", "encryption-secret")

    entities = privacy.detect(
        "At 2025-01-08 09:23 the claim PI-2024-78432 was opened. "
        "Call back on 01 677 8899."
    )
    phones = {entity.value for entity in entities if entity.entity_type == "PHONE"}

    assert phones == {"01 677 8899"}


def test_name_alias_redaction_does_not_change_larger_words():
    privacy = PrivacyService("hash-secret", "encryption-secret")
    alias = PIIEntity("NAME", "Chen", "participant_alias")

    redacted, _mappings = privacy.redact(
        "Thank you Chen. The kitchen claim is open.",
        [alias],
    )

    assert "Thank you [NAME_" in redacted
    assert "kitchen" in redacted
