from src.storage import LayeredStore


def test_store_writes_csv_and_parquet_and_upserts(tmp_path):
    store = LayeredStore(tmp_path)
    first = {
        "call_id": "call-1",
        "topic_id": "topic-1",
        "topic": "Payment",
        "subtopic": "Status",
        "sentiment": "neutral",
        "outcome": "pending",
    }
    updated = {**first, "outcome": "resolved"}

    store.upsert("refined", "topics", [first])
    store.upsert("refined", "topics", [updated])

    assert (tmp_path / "refined" / "topics.csv").exists()
    assert (tmp_path / "refined" / "topics.parquet").exists()
    records = store.records_for_call("refined", "topics", "call-1")
    assert len(records) == 1
    assert records[0]["outcome"] == "resolved"


def test_replace_call_removes_stale_derived_rows(tmp_path):
    store = LayeredStore(tmp_path)
    rows = [
        {
            "call_id": "call-1",
            "topic_id": "topic-1",
            "topic": "Payment",
            "subtopic": "Status",
            "sentiment": "neutral",
            "outcome": "pending",
        },
        {
            "call_id": "call-1",
            "topic_id": "topic-2",
            "topic": "Complaint",
            "subtopic": "Delay",
            "sentiment": "negative",
            "outcome": "escalated",
        },
    ]

    store.replace_call("refined", "topics", "call-1", rows)
    store.replace_call("refined", "topics", "call-1", [rows[0]])

    records = store.records_for_call("refined", "topics", "call-1")
    assert [record["topic_id"] for record in records] == ["topic-1"]
