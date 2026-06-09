"""Approved OpenRouter models exposed by the demo UI."""

from __future__ import annotations


MODEL_OPTIONS = (
    {
        "id": "openai/gpt-5.4",
        "label": "OpenAI GPT-5.4",
        "note": "Frontier quality; higher evaluation and generation cost.",
    },
    {
        "id": "anthropic/claude-sonnet-4.6",
        "label": "Anthropic Claude Sonnet 4.6",
        "note": "Strong instruction following and professional writing.",
    },
    {
        "id": "google/gemini-2.5-flash",
        "label": "Google Gemini 2.5 Flash",
        "note": "Lower-cost, high-throughput comparison model.",
    },
)


def model_options() -> list[dict[str, str]]:
    return [dict(option) for option in MODEL_OPTIONS]


def validate_model(model: str, fallback: str) -> str:
    selected = (model or fallback).strip()
    allowed = {option["id"] for option in MODEL_OPTIONS}
    if selected not in allowed:
        raise ValueError("Select a model from the approved model list.")
    return selected
