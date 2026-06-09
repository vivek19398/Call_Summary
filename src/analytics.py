"""CRM analytics aggregations over pseudonymised refined data."""

import re
from collections import Counter, defaultdict
from statistics import mean
from typing import Any

from src.privacy import PrivacyService
from src.storage import LayeredStore

SUCCESS_OUTCOMES = {"resolved", "information_provided"}
SEVERITY_WEIGHT = {"low": 1, "medium": 2, "high": 3, "critical": 4}


class CRMAnalytics:
    def __init__(self, store: LayeredStore, privacy: PrivacyService) -> None:
        self.store = store
        self.privacy = privacy

    def dashboard(self) -> dict[str, Any]:
        calls = self._call_details()
        participants = self.store.all_records("refined", "participant_details")
        topics = self.store.all_records("refined", "topics")
        findings = self.store.all_records("analysis", "findings")
        performance = self.store.all_records("analysis", "agent_performance")
        evaluations = self.store.all_records("analysis", "summary_evaluations")
        summaries = self.store.all_records("summary", "call_summaries")

        call_by_id = {row["call_id"]: row for row in calls}
        agent_names = self._agent_names(participants)
        agent_rows = self._agent_analytics(
            performance,
            findings,
            agent_names,
        )
        topic_rows = self._topic_analytics(topics, call_by_id)
        concern_rows = self._concern_analytics(findings, agent_names)
        call_rows = self._call_rows(
            calls,
            participants,
            topics,
            findings,
            performance,
            agent_names,
        )
        model_evaluations = self._model_evaluation_analytics(evaluations)

        durations = [
            _integer(row.get("duration_seconds"))
            for row in calls
            if _integer(row.get("duration_seconds")) > 0
        ]
        successful_calls = {
            row["call_id"]
            for row in topics
            if str(row.get("outcome", "")).lower() in SUCCESS_OUTCOMES
        }
        valid_summaries = sum(_boolean(row.get("is_valid")) for row in summaries)
        high_risk_count = sum(
            str(row.get("severity", "")).lower() in {"high", "critical"}
            for row in findings
        )

        return {
            "kpis": {
                "total_calls": len({row["call_id"] for row in calls}),
                "average_duration": _format_duration(
                    round(mean(durations)) if durations else 0
                ),
                "resolution_rate": round(
                    100 * len(successful_calls) / len(call_by_id)
                    if call_by_id
                    else 0
                ),
                "average_agent_score": round(
                    mean(row["overall_score"] for row in agent_rows)
                    if agent_rows
                    else 0
                ),
                "high_risk_findings": high_risk_count,
                "valid_summary_rate": round(
                    100 * valid_summaries / len(summaries)
                    if summaries
                    else 0
                ),
                "average_summary_evaluation": round(
                    mean(
                        _integer(row.get("overall_score"))
                        for row in evaluations
                    )
                    if evaluations
                    else 0
                ),
            },
            "agents": agent_rows,
            "topics": topic_rows,
            "concerns": concern_rows,
            "calls": call_rows,
            "model_evaluations": model_evaluations,
            "max_topic_count": max(
                (row["call_count"] for row in topic_rows),
                default=1,
            ),
            "has_data": bool(calls),
        }

    @staticmethod
    def _model_evaluation_analytics(
        evaluations: list[dict],
    ) -> list[dict[str, Any]]:
        grouped: dict[tuple[str, str, str], list[dict]] = defaultdict(list)
        for row in evaluations:
            key = (
                str(row.get("generation_model", "Unknown")),
                str(row.get("evaluator_model", "Unknown")),
                str(row.get("evaluation_profile", "balanced")),
            )
            grouped[key].append(row)

        result = []
        for (generation_model, evaluator_model, profile), rows in grouped.items():
            result.append(
                {
                    "generation_model": generation_model,
                    "evaluator_model": evaluator_model,
                    "profile": profile,
                    "run_count": len(rows),
                    "average_score": round(
                        mean(_integer(row.get("overall_score")) for row in rows)
                    ),
                    "good_rate": round(
                        100
                        * sum(str(row.get("verdict")) == "good" for row in rows)
                        / len(rows)
                    ),
                    "groundedness_score": round(
                        mean(_integer(row.get("groundedness_score")) for row in rows)
                    ),
                    "critical_facts_score": round(
                        mean(_integer(row.get("critical_facts_score")) for row in rows)
                    ),
                    "action_accuracy_score": round(
                        mean(_integer(row.get("action_accuracy_score")) for row in rows)
                    ),
                    "privacy_score": round(
                        mean(_integer(row.get("privacy_score")) for row in rows)
                    ),
                }
            )
        return sorted(
            result,
            key=lambda row: (-row["average_score"], -row["run_count"]),
        )

    def _call_details(self) -> list[dict]:
        refined = self.store.all_records("refined", "call_details")
        by_call = {row["call_id"]: row for row in refined}

        for raw in self.store.all_records("raw", "calls"):
            call_id = raw.get("call_id")
            if not call_id or call_id in by_call:
                continue
            metadata = raw.get("metadata") or {}
            by_call[call_id] = {
                "call_id": call_id,
                "direction": metadata.get("direction", "Unknown"),
                "start_time": metadata.get("transcript_start_time", ""),
                "end_time": metadata.get("transcript_end_time", ""),
                "duration_seconds": _parse_duration(
                    metadata.get("transcript_duration", "")
                ),
                "language": "English",
            }
        return list(by_call.values())

    def _agent_names(self, participants: list[dict]) -> dict[str, str]:
        mapping_rows = self.store.all_records("restricted", "pii_mapping")
        hash_names: dict[str, str] = {}
        for row in mapping_rows:
            if row.get("entity_type") not in {"NAME", "SPEAKER_LABEL"}:
                continue
            try:
                actual_value = self.privacy.decrypt(row["encrypted_value"])
            except (KeyError, ValueError):
                continue
            hash_names[str(row["entity_hash"])[:10].upper()] = actual_value

        names: dict[str, str] = {}
        for participant in participants:
            if not _boolean(participant.get("is_agent")):
                continue
            agent_id = str(participant.get("participant_id", "Unknown"))
            match = re.search(r"_([A-F0-9]{10})\]$", agent_id)
            names[agent_id] = (
                hash_names.get(match.group(1), agent_id)
                if match
                else agent_id
            )
        return names

    @staticmethod
    def _agent_analytics(
        performance: list[dict],
        findings: list[dict],
        agent_names: dict[str, str],
    ) -> list[dict]:
        grouped: dict[str, list[dict]] = defaultdict(list)
        for row in performance:
            grouped[str(row.get("agent_id", "Unknown"))].append(row)

        concern_counts = Counter(
            str(row.get("speaker_id", "Unknown"))
            for row in findings
            if str(row.get("severity", "")).lower() in {"medium", "high", "critical"}
        )
        result = []
        for agent_id, rows in grouped.items():
            empathy = round(mean(_integer(row.get("empathy_score")) for row in rows))
            clarity = round(mean(_integer(row.get("clarity_score")) for row in rows))
            compliance = round(
                mean(_integer(row.get("compliance_score")) for row in rows)
            )
            resolution = round(
                mean(_integer(row.get("resolution_score")) for row in rows)
            )
            strengths = _common_items(rows, "strengths")
            coaching = _common_items(rows, "coaching_opportunities")
            result.append(
                {
                    "agent_id": agent_id,
                    "agent_name": agent_names.get(agent_id, agent_id),
                    "call_count": len({row.get("call_id") for row in rows}),
                    "empathy_score": empathy,
                    "clarity_score": clarity,
                    "compliance_score": compliance,
                    "resolution_score": resolution,
                    "overall_score": round(
                        mean((empathy, clarity, compliance, resolution))
                    ),
                    "concern_count": concern_counts[agent_id],
                    "top_strength": strengths[0] if strengths else "No data",
                    "coaching_area": coaching[0] if coaching else "No data",
                }
            )
        return sorted(
            result,
            key=lambda row: (-row["overall_score"], -row["call_count"]),
        )

    @staticmethod
    def _topic_analytics(
        topics: list[dict],
        calls: dict[str, dict],
    ) -> list[dict]:
        grouped: dict[str, list[dict]] = defaultdict(list)
        for row in topics:
            grouped[str(row.get("topic", "Unknown"))].append(row)

        result = []
        for topic, rows in grouped.items():
            call_ids = {row.get("call_id") for row in rows}
            durations = [
                _integer(calls[call_id].get("duration_seconds"))
                for call_id in call_ids
                if call_id in calls
            ]
            outcomes = Counter(str(row.get("outcome", "unknown")) for row in rows)
            sentiments = Counter(str(row.get("sentiment", "neutral")) for row in rows)
            result.append(
                {
                    "topic": topic,
                    "call_count": len(call_ids),
                    "average_duration": _format_duration(
                        round(mean(durations)) if durations else 0
                    ),
                    "top_outcome": outcomes.most_common(1)[0][0],
                    "top_sentiment": sentiments.most_common(1)[0][0],
                }
            )
        return sorted(result, key=lambda row: (-row["call_count"], row["topic"]))

    @staticmethod
    def _concern_analytics(
        findings: list[dict],
        agent_names: dict[str, str],
    ) -> list[dict]:
        result = []
        for row in findings:
            severity = str(row.get("severity", "low")).lower()
            if severity == "low" and row.get("category") == "pii_exposure":
                continue
            speaker_id = str(row.get("speaker_id", "Unknown"))
            result.append(
                {
                    "severity": severity,
                    "category": row.get("category", "Unknown"),
                    "agent": agent_names.get(speaker_id, speaker_id),
                    "evidence": row.get("evidence", ""),
                    "recommended_action": row.get("recommended_action", ""),
                }
            )
        return sorted(
            result,
            key=lambda row: -SEVERITY_WEIGHT.get(row["severity"], 0),
        )

    @staticmethod
    def _call_rows(
        calls: list[dict],
        participants: list[dict],
        topics: list[dict],
        findings: list[dict],
        performance: list[dict],
        agent_names: dict[str, str],
    ) -> list[dict]:
        agent_by_call: dict[str, str] = {}
        for row in participants:
            if _boolean(row.get("is_agent")):
                agent_id = str(row.get("participant_id", "Unknown"))
                agent_by_call[str(row.get("call_id"))] = agent_names.get(
                    agent_id,
                    agent_id,
                )

        topics_by_call: dict[str, list[str]] = defaultdict(list)
        for row in topics:
            topics_by_call[str(row.get("call_id"))].append(str(row.get("topic")))

        findings_by_call = Counter(str(row.get("call_id")) for row in findings)
        scores_by_call: dict[str, list[int]] = defaultdict(list)
        for row in performance:
            scores_by_call[str(row.get("call_id"))].append(
                round(
                    mean(
                        (
                            _integer(row.get("empathy_score")),
                            _integer(row.get("clarity_score")),
                            _integer(row.get("compliance_score")),
                            _integer(row.get("resolution_score")),
                        )
                    )
                )
            )

        result = []
        for row in calls:
            call_id = str(row.get("call_id"))
            scores = scores_by_call.get(call_id, [])
            result.append(
                {
                    "call_id": call_id,
                    "start_time": row.get("start_time", ""),
                    "direction": row.get("direction", "Unknown"),
                    "duration": _format_duration(
                        _integer(row.get("duration_seconds"))
                    ),
                    "agent": agent_by_call.get(call_id, "Unknown"),
                    "topics": ", ".join(dict.fromkeys(topics_by_call.get(call_id, []))),
                    "agent_score": round(mean(scores)) if scores else 0,
                    "finding_count": findings_by_call[call_id],
                }
            )
        return sorted(result, key=lambda row: str(row["start_time"]), reverse=True)


def _parse_duration(value: str) -> int:
    parts = str(value).split(":")
    try:
        values = [int(part) for part in parts]
    except ValueError:
        return 0
    if len(values) == 2:
        return values[0] * 60 + values[1]
    if len(values) == 3:
        return values[0] * 3600 + values[1] * 60 + values[2]
    return 0


def _format_duration(seconds: int) -> str:
    minutes, remaining = divmod(max(0, seconds), 60)
    hours, minutes = divmod(minutes, 60)
    if hours:
        return f"{hours}h {minutes:02d}m"
    return f"{minutes}m {remaining:02d}s"


def _integer(value: Any) -> int:
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return 0


def _boolean(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"true", "1", "yes"}


def _common_items(rows: list[dict], field: str) -> list[str]:
    items: list[str] = []
    for row in rows:
        value = row.get(field, [])
        if isinstance(value, list):
            items.extend(str(item) for item in value)
    return [item for item, _count in Counter(items).most_common()]
