"""Input and model-output validation."""

import re
from dataclasses import dataclass

MAX_SUMMARY_CHARS = 1_500
REQUIRED_HEADERS = ("Subject:", "Executive Summary:", "Next Steps:")
CONDITIONAL_HEADERS = (
    "Liability Summary:",
    "Negotiation Summary:",
    "Vehicle Damage:",
    "Injury:",
    "Property:",
)
SECTION_HEADERS = REQUIRED_HEADERS + CONDITIONAL_HEADERS
INLINE_LABELS = (
    "Caller:",
    "Vehicle Status:",
    "Towage:",
    "Car hire:",
    "Treatment:",
    "Other:",
)


@dataclass(frozen=True)
class ValidationResult:
    is_valid: bool
    issues: list[str]
    character_count: int


def clean_transcript(value: str) -> str:
    """Normalize line endings and reject unusable transcript input."""
    normalized = value.replace("\x00", "").replace("\r\n", "\n").strip()
    if not normalized:
        raise ValueError("Enter a transcript or upload a text file.")
    if len(normalized) < 30:
        raise ValueError("The transcript is too short to summarise reliably.")
    return normalized


def clean_model_output(value: str) -> str:
    """Remove common model wrappers without changing summary facts."""
    cleaned = value.strip()
    if cleaned.startswith("```") and cleaned.endswith("```"):
        cleaned = re.sub(r"^```(?:text|markdown)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    cleaned = cleaned.replace("\r\n", "\n")
    for header in SECTION_HEADERS:
        label = re.escape(header)
        cleaned = re.sub(
            rf"(?im)^[ \t]*(?:#{{1,6}}[ \t]*)?(?:\*\*|__)?{label}"
            rf"(?:\*\*|__)?[ \t]*(.*)$",
            lambda match, canonical=header: (
                f"{canonical}\n{match.group(1).strip()}"
                if match.group(1).strip()
                else canonical
            ),
            cleaned,
        )
    for label_text in INLINE_LABELS:
        label = re.escape(label_text)
        cleaned = re.sub(
            rf"(?im)^[ \t]*(?:#{{1,6}}[ \t]*)?(?:\*\*|__)?{label}"
            rf"(?:\*\*|__)?[ \t]*(.*)$",
            lambda match, canonical=label_text: (
                f"{canonical} {match.group(1).strip()}".rstrip()
            ),
            cleaned,
        )
    cleaned = re.sub(r"^[•*]\s+", "- ", cleaned, flags=re.MULTILINE)
    return cleaned.strip()


def extract_action_items(summary: str) -> list[str]:
    """Extract actionable owner-and-task bullets from the Next Steps section."""
    next_steps_match = re.search(
        r"Next Steps:\s*\n(.+?)(?=\n(?:"
        + "|".join(re.escape(header) for header in CONDITIONAL_HEADERS)
        + r")|\Z)",
        summary,
        re.DOTALL,
    )
    if not next_steps_match:
        return []

    actions: list[str] = []
    for raw_line in next_steps_match.group(1).splitlines():
        line = re.sub(r"^\s*[-•*]\s*", "", raw_line).strip()
        owner, separator, action = line.partition(":")
        if not separator:
            continue
        action = action.strip()
        if not action or action.casefold() in {"none", "n/a", "not applicable"}:
            continue
        actions.append(f"{owner.strip()}: {action}")
    return actions


def validate_summary(summary: str) -> ValidationResult:
    issues: list[str] = []
    character_count = len(summary)

    if character_count > MAX_SUMMARY_CHARS:
        issues.append(
            f"Summary is {character_count} characters; maximum is "
            f"{MAX_SUMMARY_CHARS}."
        )

    if not re.search(
        r"^Caller:\s*.+,\s*.+,\s*(?:inbound|outbound)\s*$",
        summary,
        re.IGNORECASE | re.MULTILINE,
    ):
        issues.append(
            "Caller must include name, relationship, and inbound/outbound direction."
        )

    for header in REQUIRED_HEADERS:
        if header not in summary:
            issues.append(f"Missing required section: {header}")

    subject_match = re.search(r"Subject:\s*\n([^\n]+)", summary)
    if not subject_match or not subject_match.group(1).strip():
        issues.append("Subject must contain one concise line.")

    executive_match = re.search(
        r"Executive Summary:\s*\n(.+?)(?=\nNext Steps:)",
        summary,
        re.DOTALL,
    )
    if executive_match:
        executive = executive_match.group(1).strip()
        first_line = executive.splitlines()[0] if executive else ""
        if first_line.startswith("- "):
            issues.append("Executive Summary must begin with a short paragraph.")
        if not re.search(r"^-\s+\S+", executive, re.MULTILINE):
            issues.append("Executive Summary must include at least one key-detail bullet.")

    next_steps_match = re.search(
        r"Next Steps:\s*\n(.+?)(?=\n(?:"
        + "|".join(re.escape(header) for header in CONDITIONAL_HEADERS)
        + r")|\Z)",
        summary,
        re.DOTALL,
    )
    if next_steps_match:
        next_steps = next_steps_match.group(1)
        if not re.search(r"^[^:\n]+:\s*\S+", next_steps, re.MULTILINE):
            issues.append("Next Steps must include a company action.")
        if not re.search(r"^Other:\s*\S+", next_steps, re.MULTILINE):
            issues.append('Next Steps must include "Other: [action or None]".')

    if "Vehicle Damage:" in summary:
        for label in ("Vehicle Status:", "Towage:", "Car hire:"):
            if label not in summary:
                issues.append(f"Vehicle Damage is missing {label}")

    return ValidationResult(not issues, issues, character_count)
