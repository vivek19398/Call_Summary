import json

import pytest

from src.ai_layers import AIServiceError, OpenRouterAI, _parse_json_object


def _ai_without_client() -> OpenRouterAI:
    return object.__new__(OpenRouterAI)


def test_parse_json_object_accepts_provider_text_wrapper():
    result = _parse_json_object(
        'Here is the result:\n```json\n{"criteria": {}, "verdict": "good"}\n```\n'
        "Evaluation complete."
    )

    assert result["verdict"] == "good"


def test_complete_json_retries_with_compact_instruction(monkeypatch):
    ai = _ai_without_client()
    responses = iter(
        [
            '{"criteria": {"groundedness": ',
            '{"criteria": {}, "verdict": "okay"}',
        ]
    )
    prompts = []

    def fake_request(_system_prompt, user_prompt, json_mode):
        assert json_mode is True
        prompts.append(user_prompt)
        return next(responses)

    monkeypatch.setattr(ai, "_request", fake_request)

    result = ai._complete_json("system", "evaluate")

    assert result["verdict"] == "okay"
    assert len(prompts) == 2
    assert "complete, compact JSON object only" in prompts[1]


def test_complete_json_rejects_two_malformed_responses(monkeypatch):
    ai = _ai_without_client()
    monkeypatch.setattr(
        ai,
        "_request",
        lambda *_args, **_kwargs: "not json",
    )

    with pytest.raises(AIServiceError, match="invalid JSON"):
        ai._complete_json("system", "evaluate")


def test_parse_json_object_rejects_array():
    with pytest.raises(json.JSONDecodeError):
        _parse_json_object('["not", "an", "object"]')
