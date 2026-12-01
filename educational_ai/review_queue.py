"""Teacher-reviewed knowledge queue, isolated from student chat history."""
from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path
from typing import Any


FORBIDDEN_FIELDS = frozenset({
    "student_id", "student_name", "telegram_id", "telegram_user_id",
    "telegram_username", "user_id", "user_ids", "chat_id", "chat_ids",
    "chat_history", "conversation_history", "raw_messages", "messages",
    "phone", "email", "username", "first_name", "last_name",
    "full_name", "display_name", "contact", "ip_address",
    "session_token", "authorization", "api_key", "bot_token",
})


def _normalized_key(value: Any) -> str:
    return str(value).strip().casefold().replace("-", "_").replace(" ", "_")


def _contains_private_fields(value: Any) -> bool:
    if isinstance(value, dict):
        return any(
            _normalized_key(key) in FORBIDDEN_FIELDS or _contains_private_fields(item)
            for key, item in value.items()
        )
    if isinstance(value, (list, tuple)):
        return any(_contains_private_fields(item) for item in value)
    return False


class ReviewQueue:
    """Small local SQLite queue for page-provenance-complete teacher review items."""

    REQUIRED_FIELDS = (
        "subject", "question", "proposed_answer", "source_title",
        "edition", "page", "evidence",
    )

    def __init__(self, path: str | Path):
        self.path = str(path)
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as con:
            con.execute(
                "CREATE TABLE IF NOT EXISTS review_items ("
                "id TEXT PRIMARY KEY, payload TEXT NOT NULL, "
                "status TEXT NOT NULL DEFAULT 'pending', created_at INTEGER NOT NULL, "
                "reviewed_at INTEGER, reviewer TEXT, decision_note TEXT)"
            )
            con.execute(
                "CREATE INDEX IF NOT EXISTS idx_review_status "
                "ON review_items(status,created_at)"
            )

    def _connect(self):
        con = sqlite3.connect(self.path, timeout=5)
        con.row_factory = sqlite3.Row
        return con

    @staticmethod
    def _limit(value: Any, maximum: int) -> int:
        try:
            count = int(value)
        except (TypeError, ValueError) as exc:
            raise ValueError("limit must be an integer") from exc
        return max(1, min(count, maximum))

    def submit(self, item_id: str, payload: dict[str, Any]) -> None:
        if not isinstance(item_id, str) or not item_id.strip():
            raise ValueError("review item id must be a non-empty string")
        if not isinstance(payload, dict):
            raise ValueError("review item payload must be an object")
        missing = [
            key for key in self.REQUIRED_FIELDS
            if key not in payload or payload[key] in (None, "", [])
        ]
        if missing:
            raise ValueError(
                "review item requires question, answer, evidence, and page-level source provenance"
            )
        if _contains_private_fields(payload):
            raise ValueError("student identifiers and private conversation data are forbidden")
        with self._connect() as con:
            con.execute(
                "INSERT INTO review_items(id,payload,status,created_at) "
                "VALUES(?,?,'pending',?)",
                (item_id.strip(), json.dumps(payload, ensure_ascii=False), int(time.time())),
            )

    def list_pending(self, limit: int = 100) -> list[dict[str, Any]]:
        count = self._limit(limit, 500)
        with self._connect() as con:
            rows = con.execute(
                "SELECT id,payload,created_at FROM review_items "
                "WHERE status='pending' ORDER BY created_at LIMIT ?",
                (count,),
            ).fetchall()
        return [
            {"id": row["id"], "payload": json.loads(row["payload"]),
             "created_at": row["created_at"]}
            for row in rows
        ]

    def decide(
        self, item_id: str, *, approve: bool, reviewer: str, note: str = ""
    ) -> None:
        if not isinstance(item_id, str) or not item_id.strip():
            raise ValueError("review item id must be a non-empty string")
        if not isinstance(reviewer, str) or not reviewer.strip():
            raise ValueError("reviewer is required")
        if not isinstance(approve, bool):
            raise ValueError("approve must be a boolean")
        if not isinstance(note, str):
            raise ValueError("review note must be text")
        with self._connect() as con:
            cur = con.execute(
                "UPDATE review_items SET status=?,reviewed_at=?,reviewer=?,decision_note=? "
                "WHERE id=? AND status='pending'",
                (
                    "approved" if approve else "rejected",
                    int(time.time()), reviewer.strip()[:120], note[:1000], item_id.strip(),
                ),
            )
            if cur.rowcount != 1:
                raise KeyError("pending review item not found")

    def approved(self, limit: int = 500) -> list[dict[str, Any]]:
        count = self._limit(limit, 1000)
        with self._connect() as con:
            rows = con.execute(
                "SELECT id,payload,reviewer,reviewed_at FROM review_items "
                "WHERE status='approved' ORDER BY reviewed_at DESC LIMIT ?",
                (count,),
            ).fetchall()
        return [
            {"id": row["id"], "payload": json.loads(row["payload"]),
             "reviewer": row["reviewer"], "reviewed_at": row["reviewed_at"]}
            for row in rows
        ]
