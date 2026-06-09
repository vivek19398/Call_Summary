"""Layered CSV and Parquet storage with idempotent upserts."""

import json
import os
import fcntl
from contextlib import contextmanager
from pathlib import Path
from threading import Lock
from typing import Any

import pandas as pd


TABLE_KEYS = {
    ("raw", "calls"): ["raw_record_id"],
    ("refined", "call_details"): ["call_id"],
    ("refined", "participant_details"): ["call_id", "participant_id"],
    ("refined", "topics"): ["call_id", "topic_id"],
    ("refined", "content"): ["call_id", "content_id"],
    ("analysis", "findings"): ["call_id", "finding_id"],
    ("analysis", "agent_performance"): ["call_id", "agent_id"],
    ("analysis", "summary_evaluations"): ["evaluation_id"],
    ("summary", "call_summaries"): ["call_id"],
    ("restricted", "pii_mapping"): ["call_id", "entity_hash"],
    ("restricted", "access_audit"): ["access_id"],
}


class LayeredStore:
    def __init__(self, root: Path) -> None:
        self.root = root
        self._lock = Lock()
        self._lock_path = self.root / ".write.lock"
        for layer in ("raw", "refined", "analysis", "summary", "restricted"):
            directory = self.root / layer
            directory.mkdir(parents=True, exist_ok=True)
            if layer in {"raw", "restricted"}:
                os.chmod(directory, 0o700)
        self._lock_path.touch(exist_ok=True)
        os.chmod(self._lock_path, 0o600)

    def upsert(self, layer: str, table: str, records: list[dict[str, Any]]) -> None:
        if not records:
            return
        keys = TABLE_KEYS[(layer, table)]
        normalised = [_normalise_record(record) for record in records]

        with self._exclusive_write():
            existing = self.read(layer, table)
            incoming = pd.DataFrame(normalised)
            combined = pd.concat([existing, incoming], ignore_index=True)
            combined = combined.drop_duplicates(subset=keys, keep="last")
            self._write(layer, table, combined)

    def replace_call(
        self,
        layer: str,
        table: str,
        call_id: str,
        records: list[dict[str, Any]],
    ) -> None:
        """Atomically replace all records for one call in a derived table."""
        normalised = [_normalise_record(record) for record in records]
        with self._exclusive_write():
            existing = self.read(layer, table)
            if not existing.empty and "call_id" in existing:
                existing = existing.loc[existing["call_id"] != call_id]
            incoming = pd.DataFrame(normalised)
            combined = pd.concat([existing, incoming], ignore_index=True)
            if combined.empty:
                return
            keys = TABLE_KEYS[(layer, table)]
            combined = combined.drop_duplicates(subset=keys, keep="last")
            self._write(layer, table, combined)

    def read(self, layer: str, table: str) -> pd.DataFrame:
        parquet_path = self.root / layer / f"{table}.parquet"
        csv_path = self.root / layer / f"{table}.csv"
        if parquet_path.exists():
            return pd.read_parquet(parquet_path)
        if csv_path.exists():
            return pd.read_csv(csv_path, dtype=str).fillna("")
        return pd.DataFrame()

    def records_for_call(self, layer: str, table: str, call_id: str) -> list[dict]:
        frame = self.read(layer, table)
        if frame.empty or "call_id" not in frame:
            return []
        records = frame.loc[frame["call_id"] == call_id].to_dict(orient="records")
        return [{key: _restore_value(value) for key, value in row.items()} for row in records]

    def all_records(self, layer: str, table: str) -> list[dict]:
        frame = self.read(layer, table)
        if frame.empty:
            return []
        records = frame.to_dict(orient="records")
        return [{key: _restore_value(value) for key, value in row.items()} for row in records]

    def _write(self, layer: str, table: str, frame: pd.DataFrame) -> None:
        directory = self.root / layer
        csv_path = directory / f"{table}.csv"
        parquet_path = directory / f"{table}.parquet"
        csv_tmp = csv_path.with_suffix(".csv.tmp")
        parquet_tmp = parquet_path.with_suffix(".parquet.tmp")

        frame.to_csv(csv_tmp, index=False)
        frame.to_parquet(parquet_tmp, index=False)
        os.replace(csv_tmp, csv_path)
        os.replace(parquet_tmp, parquet_path)

        if layer in {"raw", "restricted"}:
            os.chmod(csv_path, 0o600)
            os.chmod(parquet_path, 0o600)

    @contextmanager
    def _exclusive_write(self):
        with self._lock:
            with self._lock_path.open("r+") as lock_file:
                fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
                try:
                    yield
                finally:
                    fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)


def _normalise_record(record: dict[str, Any]) -> dict[str, Any]:
    return {
        key: json.dumps(value, ensure_ascii=True, sort_keys=True)
        if isinstance(value, (dict, list))
        else value
        for key, value in record.items()
    }


def _restore_value(value: Any) -> Any:
    if not isinstance(value, str):
        return value
    if not value or value[0] not in "[{":
        return value
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        return value
