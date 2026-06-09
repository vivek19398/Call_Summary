"""Read-only SQL workbench over analytics-approved layered tables."""

from __future__ import annotations

import json
import sqlite3
import time
from dataclasses import dataclass
from typing import Any

import pandas as pd

from src.storage import LayeredStore


MAX_QUERY_CHARS = 10_000
MAX_RESULT_ROWS = 500
QUERY_TIMEOUT_SECONDS = 3


@dataclass(frozen=True)
class CatalogTable:
    layer: str
    source_table: str
    description: str


APPROVED_TABLES = {
    "refined_call_details": CatalogTable(
        "refined",
        "call_details",
        "One row per processed call with operational metadata.",
    ),
    "refined_participant_details": CatalogTable(
        "refined",
        "participant_details",
        "Pseudonymised customer and agent participation records.",
    ),
    "refined_topics": CatalogTable(
        "refined",
        "topics",
        "Detected call topics, outcomes, and sentiment.",
    ),
    "refined_content": CatalogTable(
        "refined",
        "content",
        "Timestamped transcript content with PII replaced by tokens.",
    ),
    "analysis_findings": CatalogTable(
        "analysis",
        "findings",
        "Compliance, conduct, vulnerability, and process findings.",
    ),
    "analysis_agent_performance": CatalogTable(
        "analysis",
        "agent_performance",
        "Per-call agent quality and coaching metrics.",
    ),
    "analysis_summary_evaluations": CatalogTable(
        "analysis",
        "summary_evaluations",
        "LLM-as-judge scores and model comparison history.",
    ),
    "summary_call_summaries": CatalogTable(
        "summary",
        "call_summaries",
        "Validated, pseudonymised call summaries.",
    ),
}


class QueryError(ValueError):
    """A safe, user-facing SQL validation or execution error."""


class SQLWorkbench:
    def __init__(self, store: LayeredStore) -> None:
        self.store = store

    def catalog(self) -> list[dict[str, Any]]:
        tables = []
        for query_name, definition in APPROVED_TABLES.items():
            frame = self.store.read(definition.layer, definition.source_table)
            tables.append(
                {
                    "name": query_name,
                    "layer": definition.layer,
                    "description": definition.description,
                    "row_count": len(frame.index),
                    "available": bool(len(frame.columns)),
                    "columns": [
                        {"name": column, "type": _sqlite_type(frame[column])}
                        for column in frame.columns
                    ],
                }
            )
        return tables

    def execute(self, query: str) -> dict[str, Any]:
        query = (query or "").strip()
        if not query:
            raise QueryError("Enter a SQL query to run.")
        if len(query) > MAX_QUERY_CHARS:
            raise QueryError(
                f"Queries must be {MAX_QUERY_CHARS:,} characters or fewer."
            )
        if query.split(None, maxsplit=1)[0].upper() not in {"SELECT", "WITH"}:
            raise QueryError("Only read-only SELECT queries are allowed.")

        connection = sqlite3.connect(":memory:")
        connection.row_factory = sqlite3.Row
        try:
            loaded_tables = self._load_tables(connection)
            if not loaded_tables:
                raise QueryError("No analytics tables contain data yet.")

            connection.execute("PRAGMA query_only = ON")
            connection.set_authorizer(_read_only_authorizer)
            started = time.monotonic()

            def stop_long_query() -> int:
                return int(time.monotonic() - started > QUERY_TIMEOUT_SECONDS)

            connection.set_progress_handler(stop_long_query, 1_000)
            try:
                cursor = connection.execute(query)
                rows = cursor.fetchmany(MAX_RESULT_ROWS + 1)
            except sqlite3.ProgrammingError as error:
                if "one statement" in str(error).lower():
                    raise QueryError("Run one SQL statement at a time.") from error
                raise QueryError(str(error)) from error
            except sqlite3.DatabaseError as error:
                message = str(error)
                if "interrupted" in message.lower():
                    message = "The query exceeded the 3 second demo limit."
                elif "not authorized" in message.lower():
                    message = "Only approved analytics tables can be read."
                raise QueryError(message) from error

            columns = [item[0] for item in cursor.description or []]
            truncated = len(rows) > MAX_RESULT_ROWS
            rows = rows[:MAX_RESULT_ROWS]
            return {
                "columns": columns,
                "rows": [[_json_value(value) for value in row] for row in rows],
                "row_count": len(rows),
                "truncated": truncated,
                "elapsed_ms": round((time.monotonic() - started) * 1_000),
            }
        finally:
            connection.close()

    def _load_tables(self, connection: sqlite3.Connection) -> list[str]:
        loaded = []
        for query_name, definition in APPROVED_TABLES.items():
            frame = self.store.read(definition.layer, definition.source_table)
            if not len(frame.columns):
                continue
            _sqlite_frame(frame).to_sql(
                query_name,
                connection,
                index=False,
                if_exists="replace",
            )
            loaded.append(query_name)
        return loaded


def _read_only_authorizer(
    action: int,
    arg1: str | None,
    _arg2: str | None,
    _database: str | None,
    _source: str | None,
) -> int:
    denied_actions = {
        sqlite3.SQLITE_INSERT,
        sqlite3.SQLITE_UPDATE,
        sqlite3.SQLITE_DELETE,
        sqlite3.SQLITE_CREATE_INDEX,
        sqlite3.SQLITE_CREATE_TABLE,
        sqlite3.SQLITE_CREATE_TEMP_INDEX,
        sqlite3.SQLITE_CREATE_TEMP_TABLE,
        sqlite3.SQLITE_CREATE_TEMP_TRIGGER,
        sqlite3.SQLITE_CREATE_TEMP_VIEW,
        sqlite3.SQLITE_CREATE_TRIGGER,
        sqlite3.SQLITE_CREATE_VIEW,
        sqlite3.SQLITE_DROP_INDEX,
        sqlite3.SQLITE_DROP_TABLE,
        sqlite3.SQLITE_DROP_TEMP_INDEX,
        sqlite3.SQLITE_DROP_TEMP_TABLE,
        sqlite3.SQLITE_DROP_TEMP_TRIGGER,
        sqlite3.SQLITE_DROP_TEMP_VIEW,
        sqlite3.SQLITE_DROP_TRIGGER,
        sqlite3.SQLITE_DROP_VIEW,
        sqlite3.SQLITE_ALTER_TABLE,
        sqlite3.SQLITE_ATTACH,
        sqlite3.SQLITE_DETACH,
        sqlite3.SQLITE_PRAGMA,
        sqlite3.SQLITE_REINDEX,
        sqlite3.SQLITE_TRANSACTION,
    }
    if action in denied_actions:
        return sqlite3.SQLITE_DENY
    if action == sqlite3.SQLITE_READ and (arg1 or "").startswith("sqlite_"):
        return sqlite3.SQLITE_DENY
    return sqlite3.SQLITE_OK


def _sqlite_frame(frame: pd.DataFrame) -> pd.DataFrame:
    converted = frame.copy()
    for column in converted.columns:
        converted[column] = converted[column].map(_sqlite_value)
    return converted


def _sqlite_value(value: Any) -> Any:
    if isinstance(value, (dict, list, tuple, set)):
        return json.dumps(value, ensure_ascii=True, sort_keys=True)
    if isinstance(value, pd.Timestamp):
        return value.isoformat()
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    if isinstance(value, (str, int, float, bytes)) or value is None:
        return value
    return str(value)


def _json_value(value: Any) -> Any:
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return value


def _sqlite_type(series: pd.Series) -> str:
    if pd.api.types.is_integer_dtype(series.dtype):
        return "integer"
    if pd.api.types.is_float_dtype(series.dtype):
        return "real"
    if pd.api.types.is_bool_dtype(series.dtype):
        return "boolean"
    return "text"
