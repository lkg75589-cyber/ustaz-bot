"""Private owner-only question tracing with seven-day local retention."""
import json
import os
import threading
import time
import secrets
from datetime import datetime, timezone
from pathlib import Path

_BASE = Path(__file__).resolve().parent.parent
_PATH = Path(os.environ.get("QUESTION_TRACE_PATH", str(_BASE / "data" / "question_traces.jsonl")))
_RETENTION = 7 * 24 * 60 * 60
_LOCK = threading.Lock()


def _trim_rows(rows, now=None):
    now = time.time() if now is None else now
    return [r for r in rows if isinstance(r, dict) and now - float(r.get("ts", 0) or 0) < _RETENTION]


def _read_rows():
    if not _PATH.exists():
        return []
    rows = []
    try:
        with _PATH.open("r", encoding="utf-8") as f:
            for line in f:
                try:
                    row = json.loads(line)
                    if isinstance(row, dict):
                        rows.append(row)
                except Exception:
                    continue
    except OSError:
        return []
    return rows


def _write_rows(rows):
    _PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = _PATH.with_suffix(".tmp")
    with tmp.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")
    os.replace(tmp, _PATH)


def _clean_sources(hits):
    out = []
    for hit in (hits or [])[:8]:
        if not isinstance(hit, dict):
            continue
        item = {}
        for key in ("title", "source", "book", "page", "pages", "subject", "score", "url", "chunk_id", "ref"):
            value = hit.get(key)
            if isinstance(value, (str, int, float)) and value != "":
                item[key] = str(value)[:300] if isinstance(value, str) else value
        raw = hit.get("raw") or hit.get("text") or hit.get("content")
        if isinstance(raw, str) and raw.strip():
            item["excerpt"] = raw.strip()[:700]
        if item:
            out.append(item)
    return out


def append_trace(question, result=None, failed=False, channel="telegram", started_at=None, meta=None):
    """Persist only the requested trace fields; deliberately excludes user/chat IDs."""
    now = time.time()
    meta = meta if isinstance(meta, dict) else {}
    answer = ""
    if isinstance(result, tuple) and result:
        answer = result[0] if isinstance(result[0], str) else ""
    elif isinstance(result, str):
        answer = result
    hits = meta.get("hits") if isinstance(meta.get("hits"), list) else []
    provider = str(meta.get("prov") or "").strip()[:160]
    subject = str(meta.get("subject") or "").strip()[:100]
    kind = str(meta.get("kind") or "").strip()[:80]
    elapsed = max(0, int((now - (started_at or now)) * 1000))
    stages = [
        {"key": "received", "label": "استلام السؤال", "status": "ok", "elapsed_ms": 0},
        {"key": "context", "label": "تحديد السياق", "status": "ok" if subject else "partial", "elapsed_ms": 0},
        {"key": "retrieval", "label": "البحث في المصادر", "status": "ok" if hits else "empty", "elapsed_ms": None},
        {"key": "evidence", "label": "الأدلة المسترجعة", "status": "ok" if hits else "missing", "elapsed_ms": None},
        {"key": "model", "label": "النموذج / المزوّد", "status": "error" if failed else ("ok" if provider else "unknown"), "provider": provider or "غير محدد", "elapsed_ms": None},
        {"key": "answer", "label": "إنتاج الجواب", "status": "error" if failed else ("ok" if answer.strip() else "empty"), "elapsed_ms": elapsed},
    ]
    attempts = []
    for attempt in (meta.get("provider_attempts") or [])[:12]:
        if isinstance(attempt, dict):
            attempts.append({
                "provider": str(attempt.get("provider") or "")[:80],
                "status": str(attempt.get("status") or "unknown")[:20],
                "elapsed_ms": max(0, int(attempt.get("elapsed_ms") or 0)),
                "part": max(1, int(attempt.get("part") or 1)),
            })
    row = {
        "id": "Q-" + datetime.fromtimestamp(now, timezone.utc).strftime("%Y%m%d-%H%M%S") + "-" + secrets.token_hex(3),
        "ts": now,
        "created_at": datetime.fromtimestamp(now, timezone.utc).isoformat(timespec="seconds"),
        "question": str(question or "")[:6000],
        "answer": answer[:20000],
        "channel": str(channel or "")[:30],
        "subject": subject,
        "kind": kind,
        "provider": provider,
        "decision": "error" if failed else ("answered" if answer.strip() else "review_required"),
        "elapsed_ms": elapsed,
        "stages": stages,
        "provider_attempts": attempts,
        "sources": _clean_sources(hits),
        "source_count": len(hits),
    }
    with _LOCK:
        rows = _trim_rows(_read_rows(), now)
        rows.append(row)
        _write_rows(rows)
    return row["id"]


def list_traces(limit=100):
    limit = max(1, min(200, int(limit or 100)))
    with _LOCK:
        rows = _trim_rows(_read_rows())
        _write_rows(rows)
    rows.sort(key=lambda r: float(r.get("ts", 0) or 0), reverse=True)
    return [{
        "id": r.get("id"), "created_at": r.get("created_at"),
        "question": (r.get("question") or "")[:300], "subject": r.get("subject"),
        "provider": r.get("provider"), "decision": r.get("decision"),
        "elapsed_ms": r.get("elapsed_ms"), "source_count": r.get("source_count", 0),
    } for r in rows[:limit]]


def get_trace(trace_id):
    trace_id = str(trace_id or "")[:64]
    if not trace_id.startswith("Q-"):
        return None
    with _LOCK:
        rows = _trim_rows(_read_rows())
        _write_rows(rows)
    for row in rows:
        if row.get("id") == trace_id:
            return row
    return None
