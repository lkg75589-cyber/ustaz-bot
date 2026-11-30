"""Export only teacher-approved, provenance-complete items for model adaptation.

No student conversation history is read by this module.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sqlite3
import unicodedata
from pathlib import Path

_FORBIDDEN_KEYS = {
    "student_id", "telegram_id", "user_id", "chat_id", "chat_history",
    "conversation_history", "raw_messages", "phone", "email", "username",
}
_REQUIRED = ("subject", "question", "proposed_answer", "source_title", "edition", "page", "evidence")


def _contains_forbidden(value):
    if isinstance(value, dict):
        for key, child in value.items():
            if str(key).casefold() in _FORBIDDEN_KEYS or _contains_forbidden(child):
                return True
    elif isinstance(value, (list, tuple)):
        return any(_contains_forbidden(child) for child in value)
    return False


def _clean(value):
    return " ".join(unicodedata.normalize("NFKC", str(value)).split()).strip()


def _group_key(question):
    # Group exact normalized question variants together so they cannot cross splits.
    return re.sub(r"[^\w\u0600-\u06ff]+", " ", _clean(question).casefold()).strip()


def _assign_splits(groups, seed):
    unique = sorted(set(groups), key=lambda group: hashlib.sha256((seed + "|" + group).encode("utf-8")).hexdigest())
    if len(unique) == 1:
        return {unique[0]: "train"}
    if len(unique) == 2:
        return {unique[0]: "train", unique[1]: "validation"}
    assigned = {}
    for group in unique:
        bucket = int(hashlib.sha256((seed + "|" + group).encode("utf-8")).hexdigest()[:8], 16) % 100
        assigned[group] = "test" if bucket < 10 else "validation" if bucket < 20 else "train"
    # Guarantee all three partitions exist when at least three independent
    # question groups exist, without ever splitting a group across partitions.
    for required in ("train", "validation", "test"):
        if required not in assigned.values():
            donor = next(name for name in ("train", "validation", "test") if sum(v == name for v in assigned.values()) > 1)
            candidate = next(group for group in unique if assigned[group] == donor)
            assigned[candidate] = required
    return assigned


def export_approved_queue(database, output, *, seed="ustaz-v1"):
    database = Path(database)
    output = Path(output)
    if not database.is_file():
        raise FileNotFoundError(database)
    with sqlite3.connect(str(database)) as con:
        con.row_factory = sqlite3.Row
        rows = con.execute(
            "SELECT id,payload,reviewer,reviewed_at FROM review_items "
            "WHERE status='approved' ORDER BY id"
        ).fetchall()

    records = []
    seen = set()
    valid_rows = []
    for row, payload, question, group in valid_rows:
        group = _group_key(question)
        if not group:
            raise ValueError("question has no usable text")
        valid_rows.append((row, payload, question, group))
    split_map = _assign_splits([item[3] for item in valid_rows], seed)
    for row in rows:
        payload = json.loads(row["payload"])
        if _contains_forbidden(payload):
            raise ValueError("approved record contains a forbidden student/private-data field")
        missing = [key for key in _REQUIRED if payload.get(key) in (None, "", [])]
        if missing:
            raise ValueError("approved record is missing required provenance or answer fields")
        if not row["reviewer"] or not row["reviewed_at"]:
            raise ValueError("approved record has no review provenance")
        question = _clean(payload["question"])
        answer = _clean(payload["proposed_answer"])
        evidence = _clean(payload["evidence"])
        subject = _clean(payload["subject"])
        if not all((question, answer, evidence, subject)):
            raise ValueError("approved record contains blank text")
        split = split_map[group]
        record_id = str(row["id"])
        if record_id in seen:
            raise ValueError("duplicate review item id")
        seen.add(record_id)
        # The target teaches answer style and citation discipline, while preserving
        # page-level evidence in the expected answer rather than training on raw chats.
        user = f"المادة: {subject}\nالسؤال: {question}\nأجب اعتماداً على الدليل الموثق فقط."
        assistant = (
            f"{answer}\n\nالمصدر: {_clean(payload['source_title'])}، "
            f"الطبعة: {_clean(payload['edition'])}، الصفحة: {_clean(payload['page'])}.\n"
            f"الدليل المعتمد: {evidence}"
        )
        records.append({
            "id": record_id,
            "split": split,
            "text": f"### المستخدم\n{user}\n\n### الأستاذ\n{assistant}",
            "provenance": {
                "subject": subject,
                "source_title": _clean(payload["source_title"]),
                "edition": _clean(payload["edition"]),
                "page": _clean(payload["page"]),
                "reviewer": _clean(row["reviewer"]),
                "reviewed_at": int(row["reviewed_at"]),
            },
        })

    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8") as stream:
        for record in records:
            stream.write(json.dumps(record, ensure_ascii=False) + "\n")
    counts = {name: sum(item["split"] == name for item in records) for name in ("train", "validation", "test")}
    return {"approved_records": len(records), "splits": counts, "output": str(output)}


def main():
    parser = argparse.ArgumentParser(description="Export teacher-approved knowledge as a leakage-aware SFT JSONL dataset.")
    parser.add_argument("--db", required=True, help="SQLite review-queue database path")
    parser.add_argument("--output", default="training/data/reviewed_sft.jsonl")
    parser.add_argument("--seed", default="ustaz-v1")
    args = parser.parse_args()
    print(json.dumps(export_approved_queue(args.db, args.output, seed=args.seed), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
