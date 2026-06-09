"""Load redacted human-reviewed examples as in-context quality guidance."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class ReferenceExample:
    name: str
    classification: str
    summary: str
    feedback: str


class ExampleLibrary:
    def __init__(self, root: Path) -> None:
        self.root = root
        self._examples = self._load()

    def guidance_for_question(self, question: str, limit: int = 3) -> str:
        """Return relevant redacted examples as style guidance, never facts."""
        if not self._examples:
            return "No reference examples are available."

        question_terms = _terms(question)
        ranked = sorted(
            self._examples,
            key=lambda item: (
                _relevance(question_terms, item),
                item.classification == "good",
                item.name,
            ),
            reverse=True,
        )
        selected = ranked[:limit]
        sections = []
        for item in selected:
            if item.classification == "good":
                sections.append(
                    f"{item.name} (good response pattern):\n"
                    f"{_clip(item.summary, 900)}"
                )
            else:
                sections.append(
                    f"{item.name} ({item.classification} reviewer lesson):\n"
                    f"{_clip(item.feedback, 650)}"
                )
        return "\n\n".join(sections)

    def guidance_for_evaluation(self, summary: str, limit: int = 4) -> str:
        """Return positive patterns and reviewer lessons for LLM evaluation."""
        if not self._examples:
            return "No reference examples are available."

        terms = _terms(summary)
        good = [item for item in self._examples if item.classification == "good"]
        lessons = [
            item for item in self._examples if item.classification in {"okay", "bad"}
        ]
        good.sort(key=lambda item: _relevance(terms, item), reverse=True)
        lessons.sort(key=lambda item: _relevance(terms, item), reverse=True)
        selected = good[: max(1, limit // 2)] + lessons[: max(1, limit // 2)]
        return "\n\n".join(
            (
                f"{item.name} (good benchmark):\n{_clip(item.summary, 850)}"
                if item.classification == "good"
                else (
                    f"{item.name} ({item.classification} reviewer feedback):\n"
                    f"{_clip(item.feedback, 650)}"
                )
            )
            for item in selected
        )

    def _load(self) -> list[ReferenceExample]:
        examples = []
        for summary_path in sorted(self.root.glob("*-summary.txt")):
            name = summary_path.name.removesuffix("-summary.txt")
            classification = name.split("-", maxsplit=1)[0]
            feedback_path = self.root / f"{name}-feedback.txt"
            examples.append(
                ReferenceExample(
                    name=name,
                    classification=classification,
                    summary=summary_path.read_text(encoding="utf-8").strip(),
                    feedback=(
                        feedback_path.read_text(encoding="utf-8").strip()
                        if feedback_path.exists()
                        else ""
                    ),
                )
            )
        return examples


def _relevance(question_terms: set[str], example: ReferenceExample) -> int:
    haystack = _terms(f"{example.summary} {example.feedback}")
    return len(question_terms & haystack)


def _terms(value: str) -> set[str]:
    ignored = {
        "about",
        "after",
        "agent",
        "call",
        "caller",
        "customer",
        "from",
        "have",
        "that",
        "the",
        "this",
        "what",
        "when",
        "where",
        "which",
        "with",
    }
    return {
        term
        for term in re.findall(r"[a-z0-9]{3,}", value.casefold())
        if term not in ignored
    }


def _clip(value: str, limit: int) -> str:
    compact = re.sub(r"\s+", " ", value).strip()
    return compact if len(compact) <= limit else compact[: limit - 1].rstrip() + "…"
