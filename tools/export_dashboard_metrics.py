"""Export privacy-safe aggregate counters for the static GitHub Pages dashboard.

Input is the existing educational AI audit JSONL. Only allow-listed status and
decision fields are read; request IDs, question hashes, prompts and answers are
never copied to the public metrics file.
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

STAGE_ALIASES = {
    "received": ("received",),
    "context": ("context", "intent", "classify", "understand"),
    "retrieval": ("retrieval", "search", "textbook", "source"),
    "evidence": ("evidence", "citation", "verify"),
    "parallel_ai": ("parallel_ai", "provider"),
    "model": ("model",),
    "answer": ("answer", "compose", "respond"),
    "abstain": ("abstain",),
    "error": ("error",),
}


def build_metrics(events_path: str | Path) -> dict:
    path = Path(events_path)
    stages = {key: 0 for key in STAGE_ALIASES}
    # A provider may fail and a later fallback may still answer successfully.
    # Keep those retries separate from request-level stage failures.
    stages["provider_errors"] = 0
    totals = {
        "total_questions": 0, "with_sources": 0, "answered": 0,
        "abstained": 0, "candidate_for_review": 0,
        "conflict_review": 0, "review_required": 0,
        "study_questions": 0, "chat_questions": 0, "follow_questions": 0,
        "unknown_intent_questions": 0, "study_with_sources": 0,
        "study_answered": 0, "study_review_required": 0,
        "study_cache_hits": 0, "subject_resolved": 0,
    }
    if not path.exists():
        return {"schema_version": 2, "status": "awaiting_bot_integration",
                "generated_at": "", **totals, "stages": stages}

    with path.open(encoding="utf-8") as stream:
        for line in stream:
            try:
                row = json.loads(line)
            except (json.JSONDecodeError, TypeError):
                continue
            if not isinstance(row, dict):
                continue
            totals["total_questions"] += 1
            intent = row.get("intent")
            is_study = intent in {"study", "follow"}
            if intent == "study":
                totals["study_questions"] += 1
            elif intent == "follow":
                totals["follow_questions"] += 1
                totals["study_questions"] += 1
            elif intent == "chat":
                totals["chat_questions"] += 1
            else:
                # Legacy rows without an intent are visible, but excluded from
                # curriculum retrieval ratios instead of guessing their class.
                totals["unknown_intent_questions"] += 1

            if is_study and row.get("cache_hit") is True:
                totals["study_cache_hits"] += 1
            if is_study and row.get("subject_resolved") is True:
                totals["subject_resolved"] += 1

            decision = row.get("decision")
            # JSON values may be lists or objects; only known string decisions are countable.
            if isinstance(decision, str):
                if decision in {"candidate_for_review", "conflict_review", "review_required"}:
                    totals[decision] += 1
                if decision in {"answered", "approved"}:
                    totals["answered"] += 1
                    if is_study:
                        totals["study_answered"] += 1
                if decision in {"abstain", "abstained"}:
                    totals["abstained"] += 1
                if decision == "review_required" and is_study:
                    totals["study_review_required"] += 1

            statuses = row.get("stage_status")
            if not isinstance(statuses, dict):
                statuses = {}
            providers = row.get("provider_status")
            if not isinstance(providers, dict):
                providers = {}
            stage_normalized = {
                str(name).lower(): str(status).lower()
                for name, status in statuses.items()
            }
            provider_normalized = {
                str(name).lower(): str(status).lower()
                for name, status in providers.items()
            }
            normalized = dict(stage_normalized)
            normalized.update(provider_normalized)
            successful = set()
            for key, aliases in STAGE_ALIASES.items():
                if key == "received":
                    stages[key] += 1
                    continue
                if key == "error":
                    # A successful request still writes the explicit stage
                    # "error": "ok". Count only negative request-level statuses.
                    if any(
                        status in {"error", "timeout"}
                        for status in stage_normalized.values()
                    ):
                        stages[key] += 1
                    continue
                matched = [status for name, status in normalized.items()
                           if any(alias in name for alias in aliases)]
                if matched and any(status == "ok" for status in matched):
                    stages[key] += 1
                    successful.add(key)
            if any(status in {"error", "timeout"} for status in provider_normalized.values()):
                stages["provider_errors"] += 1
            if is_study and ("retrieval" in successful or "evidence" in successful):
                totals["with_sources"] += 1
                totals["study_with_sources"] += 1

    return {"schema_version": 2, "status": "live",
            "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            **totals, "stages": stages}


def export_metrics(events_path: str | Path, output_path: str | Path) -> dict:
    metrics = build_metrics(events_path)
    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix(target.suffix + ".tmp")
    temporary.write_text(json.dumps(metrics, ensure_ascii=False, indent=2) + "\n",
                         encoding="utf-8")
    temporary.replace(target)
    return metrics


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--events", default="data/dashboard_events.jsonl")
    parser.add_argument("--output", default="dashboard/data/metrics.json")
    args = parser.parse_args(argv)
    metrics = export_metrics(args.events, args.output)
    print(json.dumps({key: value for key, value in metrics.items()
                      if key != "stages"}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
