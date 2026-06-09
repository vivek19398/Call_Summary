"""Deterministic parsing for tabular speech-to-text transcripts."""

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Utterance:
    sequence: int
    timestamp: str
    participant_type: str
    speaker: str
    text: str


@dataclass(frozen=True)
class ParsedTranscript:
    metadata: dict[str, str]
    utterances: list[Utterance]


def parse_transcript(transcript: str) -> ParsedTranscript:
    """Parse metadata and utterances while retaining imperfect lines."""
    metadata: dict[str, str] = {}
    utterances: list[Utterance] = []
    in_dialogue = False

    for raw_line in transcript.splitlines():
        line = raw_line.strip()
        if not line:
            continue

        if line.lower().startswith("date/time"):
            in_dialogue = True
            continue

        if not in_dialogue:
            key, separator, value = line.partition(":")
            if separator:
                metadata[_slug(key)] = value.strip()
            continue

        parts = re.split(r"\t+", raw_line.strip(), maxsplit=3)
        if len(parts) == 4:
            timestamp, participant_type, speaker, text = parts
        else:
            timestamp = ""
            participant_type = "Unknown"
            speaker = "Unknown"
            text = line

        utterances.append(
            Utterance(
                sequence=len(utterances) + 1,
                timestamp=timestamp.strip(),
                participant_type=participant_type.strip(),
                speaker=speaker.strip(),
                text=text.strip(),
            )
        )

    if not utterances:
        utterances.append(
            Utterance(
                sequence=1,
                timestamp="",
                participant_type="Unknown",
                speaker="Unknown",
                text=transcript,
            )
        )

    return ParsedTranscript(metadata=metadata, utterances=utterances)


def _slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", value.lower()).strip("_")
