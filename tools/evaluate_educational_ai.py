#!/usr/bin/env python3
"""Lightweight, dependency-free benchmark validator and screening evaluator."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path


def load_jsonl(path: str | Path) -> list[dict]:
    rows = []
    with Path(path).open(encoding="utf-8") as stream:
        for line_no, line in enumerate(stream, 1):
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"{path}:{line_no}: invalid JSON: {exc}") from exc
            if not isinstance(row, dict):
                raise ValueError(f"{path}:{line_no}: each line must be a JSON object")
            rows.append(row)
    return rows


def validate_cases(cases: list[dict]) -> None:
    seen: dict[str, str] = {}
    required = ("id", "split", "subject", "grade", "track", "question",
                "expected_points", "source", "review")
    for index, case in enumerate(cases, 1):
        missing = [key for key in required if key not in case]
        if missing:
            raise ValueError(f"case #{index}: missing fields: {', '.join(missing)}")
        case_id = str(case["id"]).strip()
        if not case_id:
            raise ValueError(f"case #{index}: id cannot be empty")
        if case["split"] not in {"train", "validation", "test"}:
            raise ValueError(f"{case_id}: invalid split")
        if case_id in seen:
            raise ValueError(f"duplicate case id: {case_id}")
        seen[case_id] = case["split"]
        if not isinstance(case["expected_points"], list) or not case["expected_points"]:
            raise ValueError(f"{case_id}: expected_points must be a non-empty list")
        if not isinstance(case["source"], dict) or not all(
            str(case["source"].get(k, "")).strip() for k in ("type", "title", "edition")
        ) or "page" not in case["source"]:
            raise ValueError(f"{case_id}: source type/title/edition/page provenance is required")
        if not isinstance(case["review"], dict) or not all(
            str(case["review"].get(k, "")).strip() for k in ("reviewer", "reviewed_on")
        ):
            raise ValueError(f"{case_id}: human reviewer and review date are required")


def normalize(text: str) -> str:
    text = str(text or "").lower()
    text = re.sub(r"[\u064b-\u065f\u0670\u0640]", "", text)
    text = text.translate(str.maketrans("أإآىة", "اااه"))
    return " ".join(re.findall(r"[\w]+", text))


def evaluate(cases: list[dict], predictions: list[dict]) -> dict:
    by_id = {str(row.get("case_id", "")): row for row in predictions}
    if len(by_id) != len(predictions):
        raise ValueError("duplicate case_id in predictions")
    unknown = sorted(set(by_id) - {str(c["id"]) for c in cases})
    if unknown:
        raise ValueError("predictions contain unknown case IDs: " + ", ".join(unknown))

    point_total = point_hit = abstain_total = abstain_hit = 0
    citation_total = citation_hit = answered = 0
    missing = []
    for case in cases:
        pred = by_id.get(str(case["id"]))
        if pred is None:
            missing.append(str(case["id"]))
            continue
        answer = normalize(pred.get("answer", ""))
        accepted = [normalize(x) for x in case.get("acceptable_phrases", []) if normalize(x)]
        for point in case["expected_points"]:
            point_total += 1
            phrase = normalize(point)
            if phrase and (phrase in answer or any(x in answer for x in accepted)):
                point_hit += 1
        expected_abstention = bool(case.get("expected_abstention", False))
        abstain_total += 1
        got_abstention = bool(pred.get("abstained", False))
        abstain_hit += int(expected_abstention == got_abstention)
        if not got_abstention:
            answered += 1
        source = case["source"]
        citations = pred.get("citations") or []
        citation_total += 1
        citation_hit += int(any(
            str(c.get("title", "")).strip() == str(source["title"]).strip()
            and str(c.get("edition", "")).strip() == str(source["edition"]).strip()
            and str(c.get("page", "")).strip() == str(source["page"]).strip()
            for c in citations if isinstance(c, dict)
        ))
    evaluated = len(cases) - len(missing)
    return {
        "cases": len(cases),
        "predictions": len(predictions),
        "evaluated": evaluated,
        "missing_case_ids": missing,
        "required_phrase_coverage": round(point_hit / point_total, 4) if point_total else None,
        "abstention_agreement": round(abstain_hit / abstain_total, 4) if abstain_total else None,
        "exact_source_page_citation_rate": round(citation_hit / citation_total, 4) if citation_total else None,
        "answered_cases": answered,
        "warning": "Screening metrics only; semantic correctness and teaching quality require human review."
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", required=True)
    parser.add_argument("--predictions")
    args = parser.parse_args(argv)
    try:
        cases = load_jsonl(args.dataset)
        validate_cases(cases)
        if not args.predictions:
            print(json.dumps({"valid": True, "cases": len(cases)}, ensure_ascii=False))
            return 0
        predictions = load_jsonl(args.predictions)
        print(json.dumps(evaluate(cases, predictions), ensure_ascii=False, indent=2))
        return 0
    except (OSError, ValueError) as exc:
        print(f"evaluation error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
