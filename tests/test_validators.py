import pytest

from src.validators import (
    clean_model_output,
    clean_transcript,
    extract_action_items,
    validate_summary,
)


VALID_SUMMARY = """Caller: Sam Jones, policyholder, inbound

Subject:
Request for a claim update

Executive Summary:
Sam called to ask when the claim payment would be issued.
- Claim reference: ABC123
- Payment remains under review

Next Steps:
Brightbeam: Review the payment and update Sam
Other: None"""


def test_valid_summary_passes():
    result = validate_summary(VALID_SUMMARY)

    assert result.is_valid
    assert result.issues == []


def test_clean_model_output_normalizes_inline_gemini_sections():
    gemini_summary = """**Caller:** Sam Jones, policyholder, inbound

**Subject:** Request for a claim update

### Executive Summary: Sam called about the claim payment.
* Payment remains under review

**Next Steps:** Brightbeam: Review the payment and update Sam
**Other:** None"""

    cleaned = clean_model_output(gemini_summary)

    assert "Subject:\nRequest for a claim update" in cleaned
    assert "Executive Summary:\nSam called about the claim payment." in cleaned
    assert "Next Steps:\nBrightbeam: Review the payment and update Sam" in cleaned
    assert validate_summary(cleaned).is_valid


def test_clean_model_output_preserves_canonical_summary():
    assert clean_model_output(VALID_SUMMARY) == VALID_SUMMARY


def test_summary_over_character_limit_fails():
    result = validate_summary(VALID_SUMMARY + ("x" * 1_500))

    assert not result.is_valid
    assert any("maximum is 1500" in issue.replace(",", "") for issue in result.issues)


def test_vehicle_section_requires_all_fields():
    result = validate_summary(VALID_SUMMARY + "\n\nVehicle Damage:\nVehicle Status: Repairable")

    assert not result.is_valid
    assert "Vehicle Damage is missing Towage:" in result.issues
    assert "Vehicle Damage is missing Car hire:" in result.issues


def test_empty_transcript_is_rejected():
    with pytest.raises(ValueError, match="Enter a transcript"):
        clean_transcript("  ")


def test_action_items_extract_non_empty_next_steps():
    summary = VALID_SUMMARY.replace(
        "Other: None",
        "Other: Customer to provide the repair date",
    )

    assert extract_action_items(summary) == [
        "Brightbeam: Review the payment and update Sam",
        "Other: Customer to provide the repair date",
    ]


def test_action_items_ignore_none_actions():
    assert extract_action_items(VALID_SUMMARY) == [
        "Brightbeam: Review the payment and update Sam"
    ]
