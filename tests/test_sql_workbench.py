from pathlib import Path

import pytest

from src.sql_workbench import MAX_RESULT_ROWS, QueryError, SQLWorkbench
from src.storage import LayeredStore


@pytest.fixture
def workbench(tmp_path: Path) -> SQLWorkbench:
    store = LayeredStore(tmp_path / "data")
    store.upsert(
        "refined",
        "call_details",
        [
            {
                "call_id": "call-1",
                "duration_seconds": 300,
                "direction": "inbound",
            },
            {
                "call_id": "call-2",
                "duration_seconds": 180,
                "direction": "outbound",
            },
        ],
    )
    store.upsert(
        "refined",
        "topics",
        [
            {"call_id": "call-1", "topic_id": "topic-1", "topic": "Claim status"},
            {"call_id": "call-2", "topic_id": "topic-2", "topic": "Renewal"},
        ],
    )
    return SQLWorkbench(store)


def test_catalog_lists_only_approved_analytics_tables(workbench: SQLWorkbench):
    catalog = workbench.catalog()
    names = {table["name"] for table in catalog}

    assert "refined_call_details" in names
    assert "analysis_findings" in names
    assert "analysis_summary_evaluations" in names
    assert "raw_calls" not in names
    assert "restricted_pii_mapping" not in names


def test_query_supports_joins_and_aggregates(workbench: SQLWorkbench):
    result = workbench.execute(
        """
        SELECT t.topic, AVG(c.duration_seconds) AS average_seconds
        FROM refined_topics AS t
        JOIN refined_call_details AS c USING (call_id)
        GROUP BY t.topic
        ORDER BY average_seconds DESC
        """
    )

    assert result["columns"] == ["topic", "average_seconds"]
    assert result["rows"] == [["Claim status", 300.0], ["Renewal", 180.0]]


@pytest.mark.parametrize(
    "query",
    [
        "DELETE FROM refined_call_details",
        "DROP TABLE refined_call_details",
        "PRAGMA table_info(refined_call_details)",
        "WITH target AS (SELECT 1) DELETE FROM refined_call_details",
    ],
)
def test_query_rejects_mutating_or_privileged_sql(
    workbench: SQLWorkbench,
    query: str,
):
    with pytest.raises(QueryError):
        workbench.execute(query)


def test_query_rejects_multiple_statements(workbench: SQLWorkbench):
    with pytest.raises(QueryError, match="one SQL statement"):
        workbench.execute(
            "SELECT * FROM refined_call_details; "
            "SELECT * FROM refined_topics;"
        )


def test_query_caps_displayed_rows(tmp_path: Path):
    store = LayeredStore(tmp_path / "data")
    store.upsert(
        "refined",
        "call_details",
        [
            {
                "call_id": f"call-{index}",
                "duration_seconds": index,
            }
            for index in range(MAX_RESULT_ROWS + 10)
        ],
    )

    result = SQLWorkbench(store).execute("SELECT * FROM refined_call_details")

    assert result["row_count"] == MAX_RESULT_ROWS
    assert result["truncated"] is True
