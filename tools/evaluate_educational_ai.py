#!/usr/bin/env python3
"""Lightweight, dependency-free benchmark validator and screening evaluator."""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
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
    if not isinstance(cases, list):
        raise ValueError("cases must be a list of objects")
    seen: dict[str, str] = {}
    required = ("id", "split", "subject", "grade", "track", "question",
                "expected_points", "source", "review")
    for index, case in enumerate(cases, 1):
        if not isinstance(case, dict):
            raise ValueError(f"case #{index}: each case must be an object")
        missing = [key for key in required if key not in case]
        if missing:
            raise ValueError(f"case #{index}: missing fields: {', '.join(missing)}")
        case_id = case["id"]
        if not isinstance(case_id, str) or not case_id.strip():
            raise ValueError(f"case #{index}: id must be a non-empty string")
        split = case["split"]
        if not isinstance(split, str) or split not in {"train", "validation", "test"}:
            raise ValueError(f"{case_id}: invalid split")
        if case_id in seen:
            raise ValueError(f"duplicate case id: {case_id}")
        seen[case_id] = split

        for field in ("subject", "grade", "track", "question"):
            if not isinstance(case[field], str) or not case[field].strip():
                raise ValueError(f"{case_id}: {field} must be a non-empty string")
        points = case["expected_points"]
        if (not isinstance(points, list) or not points
                or any(not isinstance(point, str) or not point.strip() for point in points)):
            raise ValueError(f"{case_id}: expected_points must be a non-empty list of strings")
        if "acceptable_phrases" in case and (
            not isinstance(case["acceptable_phrases"], list)
            or any(not isinstance(item, str) for item in case["acceptable_phrases"])
        ):
            raise ValueError(f"{case_id}: acceptable_phrases must be a list of strings")
        if "expected_abstention" in case and not isinstance(case["expected_abstention"], bool):
            raise ValueError(f"{case_id}: expected_abstention must be a boolean")

        source = case["source"]
        source_types = {"student_textbook", "official_curriculum", "catalogue_metadata", "teacher_reviewed"}
        if not isinstance(source, dict):
            raise ValueError(f"{case_id}: source must be an object")
        if source.get("type") not in source_types:
            raise ValueError(f"{case_id}: invalid source type")
        if any(not isinstance(source.get(key), str) or not source[key].strip()
               for key in ("title", "edition")):
            raise ValueError(f"{case_id}: source title and edition are required")
        page = source.get("page")
        if isinstance(page, bool) or not isinstance(page, (str, int)) or not str(page).strip():
            raise ValueError(f"{case_id}: source page is required")

        review = case["review"]
        if not isinstance(review, dict):
            raise ValueError(f"{case_id}: review must be an object")
        if any(not isinstance(review.get(key), str) or not review[key].strip()
               for key in ("reviewer", "reviewed_on")):
            raise ValueError(f"{case_id}: human reviewer and review date are required")
        try:
            date.fromisoformat(review["reviewed_on"])
        except ValueError as exc:
            raise ValueError(f"{case_id}: reviewed_on must be an ISO date") from exc

def normalize(text: str) -> str:
    text = str(text or "").lower()
    text = re.sub(r"[\u064b-\u065f\u0670\u0640]", "", text)
    text = text.translate(str.maketrans("أإآىة", "ااايه"))
    return " ".join(re.findall(r"[\w]+", text))


def evaluate(cases: list[dict], predictions: list[dict]) -> dict:
    validate_cases(cases)
    if not isinstance(predictions, list):
        raise ValueError("predictions must be a list of objects")

    by_id = {}
    for index, row in enumerate(predictions, 1):
        if not isinstance(row, dict):
            raise ValueError(f"prediction #{index}: each prediction must be an object")
        case_id = row.get("case_id")
        if not isinstance(case_id, str) or not case_id.strip():
            raise ValueError(f"prediction #{index}: case_id must be a non-empty string")
        if case_id in by_id:
            raise ValueError("duplicate case_id in predictions")
        answer = row.get("answer", "")
        if not isinstance(answer, str):
            raise ValueError(f"{case_id}: answer must be a string")
        if "abstained" in row and not isinstance(row["abstained"], bool):
            raise ValueError(f"{case_id}: abstained must be a boolean")
        citations = row.get("citations", [])
        if not isinstance(citations, list) or any(not isinstance(item, dict) for item in citations):
            raise ValueError(f"{case_id}: citations must be a list of objects")
        by_id[case_id] = row

    known_ids = {case["id"] for case in cases}
    unknown = sorted(set(by_id) - known_ids)
    if unknown:
        raise ValueError("predictions contain unknown case IDs: " + ", ".join(unknown))

    point_total = point_hit = abstain_total = abstain_hit = 0
    citation_total = citation_hit = answered = 0
    missing = []
    for case in cases:
        pred = by_id.get(case["id"])
        if pred is None:
            missing.append(case["id"])
            continue
        answer = normalize(pred.get("answer", ""))
        for point in case["expected_points"]:
            point_total += 1
            phrase = normalize(point)
            if phrase and phrase in answer:
                point_hit += 1
        expected_abstention = case.get("expected_abstention", False)
        got_abstention = pred.get("abstained", False)
        abstain_total += 1
        abstain_hit += int(expected_abstention == got_abstention)
        if not got_abstention:
            answered += 1
        source = case["source"]
        citations = pred.get("citations", [])
        citation_total += 1
        citation_hit += int(any(
            str(c.get("title", "")).strip() == source["title"].strip()
            and str(c.get("edition", "")).strip() == source["edition"].strip()
            and str(c.get("page", "")).strip() == str(source["page"]).strip()
            for c in citations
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
