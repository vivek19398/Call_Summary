from pathlib import Path

from src.example_library import ExampleLibrary


def test_example_library_uses_good_examples_and_reviewer_feedback(tmp_path: Path):
    (tmp_path / "good-1-summary.txt").write_text(
        "Caller: [CALLER_1], policyholder, inbound\n"
        "Subject:\nRepair timeline",
        encoding="utf-8",
    )
    (tmp_path / "good-1-feedback.txt").write_text(
        "Good summary.",
        encoding="utf-8",
    )
    (tmp_path / "bad-1-summary.txt").write_text(
        "Incorrect repair summary.",
        encoding="utf-8",
    )
    (tmp_path / "bad-1-feedback.txt").write_text(
        "The repair date was invented.",
        encoding="utf-8",
    )

    guidance = ExampleLibrary(tmp_path).guidance_for_question(
        "What was the repair timeline?",
        limit=2,
    )

    assert "good response pattern" in guidance
    assert "reviewer lesson" in guidance
    assert "The repair date was invented." in guidance
