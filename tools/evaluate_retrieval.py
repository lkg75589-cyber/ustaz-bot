#!/usr/bin/env python3
"""Evaluate textbook retrieval against teacher-verified source/page labels.

The scorer reports Recall@1, Recall@5 and mean reciprocal rank (MRR). It does
not judge answer correctness or teaching quality.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict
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
                raise ValueError(f"{path}:{line_no}: each line must be an object")
            rows.append(row)
    return rows


def normalize(value: object) -> str:
    text = str(value or "").strip().lower()
    text = re.sub(r"[\u064b-\u065f\u0670\u0640]", "", text)
    text = text.translate(str.maketrans({
        "أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي", "ة": "ه",
        "٠": "0", "١": "1", "٢": "2", "٣": "3", "٤": "4",
        "٥": "5", "٦": "6", "٧": "7", "٨": "8", "٩": "9",
    }))
    return " ".join(re.findall(r"[\w]+", text))


def normalize_page(value: object) -> str:
    text = normalize(value)
    digits = "".join(re.findall(r"\d+", text))
    return digits or text


def validate_cases(cases: list[dict]) -> None:
    seen = set()
    for index, case in enumerate(cases, 1):
        if not isinstance(case, dict):
            raise ValueError(f"case #{index}: expected an object")
        case_id = case.get("id")
        if not isinstance(case_id, str) or not case_id.strip():
            raise ValueError(f"case #{index}: id is required")
        if case_id in seen:
            raise ValueError(f"duplicate case id: {case_id}")
        seen.add(case_id)
        if case.get("split") not in {"train", "validation", "test"}:
            raise ValueError(f"{case_id}: invalid split")
        for field in ("subject", "grade", "track", "question"):
            if not isinstance(case.get(field), str) or not case[field].strip():
                raise ValueError(f"{case_id}: {field} is required")
        source = case.get("source")
        if not isinstance(source, dict):
            raise ValueError(f"{case_id}: source must be an object")
        for field in ("title", "edition"):
            if not isinstance(source.get(field), str) or not source[field].strip():
                raise ValueError(f"{case_id}: source.{field} is required")
        page = source.get("page")
        if isinstance(page, bool) or not isinstance(page, (str, int)) or not str(page).strip():
            raise ValueError(f"{case_id}: source.page is required")
        review = case.get("review")
        if not isinstance(review, dict):
            raise ValueError(f"{case_id}: review must be an object")
        for field in ("reviewer", "reviewed_on"):
            if not isinstance(review.get(field), str) or not review[field].strip():
                raise ValueError(f"{case_id}: review.{field} is required")
        try:
            date.fromisoformat(review["reviewed_on"])
        except ValueError as exc:
            raise ValueError(f"{case_id}: review.reviewed_on must be an ISO date") from exc


def normalize_edition(value: object) -> str:
    """Compare edition ranges with the ending year stored by the live source index."""
    text = normalize(value)
    years = [int(year) for year in re.findall(r"(?<!\\d)(20\\d{2})(?!\\d)", text)]
    return f"year:{max(years)}" if years else text


def _is_correct_hit(hit: dict, source: dict) -> bool:
    # search_chunks() returns sources.year, not an edition string. Accept that
    # exact live result shape as well as offline fixtures using "edition".
    hit_edition = hit.get("edition") or hit.get("year") or ""
    return (
        normalize(hit.get("title")) == normalize(source["title"])
        and normalize_edition(hit_edition) == normalize_edition(source["edition"])
        and normalize_page(hit.get("page")) == normalize_page(source["page"])
    )


def evaluate(cases: list[dict], predictions: list[dict], k: int = 5, split: str = "test") -> dict:
    validate_cases(cases)
    if split not in {"train", "validation", "test", "all"}:
        raise ValueError("split must be train, validation, test, or all")
    if not isinstance(k, int) or isinstance(k, bool) or k < 1 or k > 20:
        raise ValueError("k must be an integer between 1 and 20")
    if not isinstance(predictions, list):
        raise ValueError("predictions must be a list")

    cases = [case for case in cases if split == "all" or case["split"] == split]
    by_id = {}
    known_ids = {case["id"] for case in cases}
    for index, prediction in enumerate(predictions, 1):
        if not isinstance(prediction, dict):
            raise ValueError(f"prediction #{index}: expected an object")
        case_id = prediction.get("case_id")
        if not isinstance(case_id, str) or not case_id.strip():
            raise ValueError(f"prediction #{index}: case_id is required")
        if case_id not in known_ids:
            raise ValueError(f"unknown prediction case_id: {case_id}")
        if case_id in by_id:
            raise ValueError(f"duplicate prediction case_id: {case_id}")
        hits = prediction.get("hits", [])
        if not isinstance(hits, list) or any(not isinstance(hit, dict) for hit in hits):
            raise ValueError(f"{case_id}: hits must be a list of objects")
        by_id[case_id] = hits

    by_subject = defaultdict(lambda: {"cases": 0, "hit_at_1": 0, "hit_at_k": 0, "rr_sum": 0.0})
    hit1 = hitk = rr_sum = 0
    case_details = []
    missing_ids = []

    for case in cases:
        case_id = case["id"]
        hits = by_id.get(case_id)
        if hits is None:
            hits = []
            missing_ids.append(case_id)
        source = case["source"]
        rank = next(
            (position for position, hit in enumerate(hits, 1) if _is_correct_hit(hit, source)),
            None,
        )
        one = int(rank == 1)
        top_k = int(rank is not None and rank <= k)
        reciprocal_rank = 1.0 / rank if rank else 0.0
        hit1 += one
        hitk += top_k
        rr_sum += reciprocal_rank

        subject = case["subject"]
        bucket = by_subject[subject]
        bucket["cases"] += 1
        bucket["hit_at_1"] += one
        bucket["hit_at_k"] += top_k
        bucket["rr_sum"] += reciprocal_rank
        case_details.append({
            "case_id": case_id,
            "subject": subject,
            "rank": rank,
            "reciprocal_rank": round(reciprocal_rank, 6),
            "hit_at_1": bool(one),
            f"hit_at_{k}": bool(top_k),
            "prediction_count": len(hits),
        })

    total = len(cases)
    per_subject = {}
    for subject, values in sorted(by_subject.items()):
        count = values["cases"]
        per_subject[subject] = {
            "cases": count,
            "recall_at_1": round(values["hit_at_1"] / count, 4) if count else 0.0,
            f"recall_at_{k}": round(values["hit_at_k"] / count, 4) if count else 0.0,
            "mrr": round(values["rr_sum"] / count, 4) if count else 0.0,
        }

    return {
        "cases": total,
        "predictions": len(predictions),
        "missing_case_ids": missing_ids,
        "recall_at_1": round(hit1 / total, 4) if total else None,
        f"recall_at_{k}": round(hitk / total, 4) if total else None,
        "mrr": round(rr_sum / total, 4) if total else None,
        "per_subject": per_subject,
        "case_results": case_details,
        "warning": (
            "Retrieval-only screening metric. A hit means the exact teacher-verified "
            "book edition and page appeared in the ranked results; it does not prove "
            "the generated answer is correct."
        ),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", required=True, help="Teacher-verified retrieval cases JSONL")
    parser.add_argument("--predictions", required=True, help="Retrieved hits JSONL")
    parser.add_argument("--k", type=int, default=5)
    parser.add_argument(
        "--split", choices=("train", "validation", "test", "all"), default="test",
        help="Evaluate only this data split; defaults to the held-out test split",
    )
    parser.add_argument("--output", help="Optional JSON report path")
    args = parser.parse_args(argv)
    try:
        cases = load_jsonl(args.cases)
        predictions = load_jsonl(args.predictions)
        report = evaluate(cases, predictions, args.k, args.split)
    except (OSError, ValueError) as exc:
        print(f"retrieval evaluation error: {exc}", file=sys.stderr)
        return 2
    rendered = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        target = Path(args.output)
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_suffix(target.suffix + ".tmp")
        temporary.write_text(rendered, encoding="utf-8")
        temporary.replace(target)
    print(rendered, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
