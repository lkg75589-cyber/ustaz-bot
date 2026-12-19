"""Owner-only, live question execution traces with seven-day local retention."""
import json, os, re, secrets, threading, time
from datetime import datetime, timezone
from pathlib import Path

_BASE = Path(__file__).resolve().parent.parent
_PATH = Path(os.environ.get("QUESTION_TRACE_PATH", str(_BASE / "data" / "question_traces.jsonl")))
_RETENTION = 7 * 24 * 60 * 60
_MAX_EVENTS = 160
_LOCK = threading.RLock()
_CTX = threading.local()
_RUNNING = {}  # trace_id -> in-memory trace row; persisted once at finish
_LAST_PRUNE_MONOTONIC = time.monotonic()
_PRUNE_INTERVAL_SECONDS = 60 * 60


def _now_iso(ts=None):
    return datetime.fromtimestamp(time.time() if ts is None else ts, timezone.utc).isoformat(timespec="seconds")


def _trim_rows(rows, now=None):
    now = time.time() if now is None else now
    kept = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        try:
            if now - float(row.get("ts", 0) or 0) < _RETENTION:
                kept.append(row)
        except (TypeError, ValueError):
            continue
    return kept


def _read_rows():
    """Read and sanitize persisted rows; rewrite only when a legacy row changes."""
    if not _PATH.exists():
        return []
    rows = []
    needs_legacy_rewrite = False
    try:
        with _PATH.open("r", encoding="utf-8") as stream:
            for line in stream:
                try:
                    row = json.loads(line)
                    if isinstance(row, dict):
                        before = json.dumps(row, ensure_ascii=False, sort_keys=True)
                        clean = _sanitize_trace_row(row)
                        after = json.dumps(clean, ensure_ascii=False, sort_keys=True)
                        if before != after:
                            needs_legacy_rewrite = True
                        rows.append(clean)
                except (ValueError, TypeError):
                    continue
    except OSError:
        return []
    if needs_legacy_rewrite:
        _write_rows(rows)
    return rows

def _write_rows(rows):
    _PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = _PATH.with_suffix(".tmp")
    with tmp.open("w", encoding="utf-8") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")
    os.replace(tmp, _PATH)


def _redact_text(value, limit=700):
    """Redact common credential formats before free text is persisted."""
    text = str(value or "")
    patterns = (
        (r"(?i)(\b(?:api[_-]?key|token|access[_-]?token|refresh[_-]?token|client[_-]?secret|secret|password|authorization|private[_-]?key)\b\s*[:=]\s*)[^\s,;]+", r"\1[REDACTED]"),
        (r"(?i)(\bBearer\s+)[A-Za-z0-9._~+/=-]+", r"\1[REDACTED]"),
        (r"\bsk-[A-Za-z0-9_-]{16,}\b", "[REDACTED_KEY]"),
        (r"\bgsk_[A-Za-z0-9_-]{16,}\b", "[REDACTED_KEY]"),
        (r"\bAIza[0-9A-Za-z_-]{20,}\b", "[REDACTED_KEY]"),
        (r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}\b", "[REDACTED_GITHUB_TOKEN]"),
        (r"\bgithub_pat_[A-Za-z0-9_]{20,}\b", "[REDACTED_GITHUB_TOKEN]"),
        (r"\bhf_[A-Za-z0-9]{20,}\b", "[REDACTED_KEY]"),
        (r"\bxox[baprs]-[A-Za-z0-9-]{16,}\b", "[REDACTED_TOKEN]"),
        (r"\bAKIA[0-9A-Z]{16}\b", "[REDACTED_AWS_KEY]"),
        (r"\b\d{6,}:[A-Za-z0-9_-]{20,}\b", "[REDACTED_BOT_TOKEN]"),
        (r"(?i)([?&](?:key|token|api_key|access_token)=)[^&\s]+", r"\1[REDACTED]"),
        (r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b", "[REDACTED_JWT]"),
    )
    for pattern, replacement in patterns:
        text = re.sub(pattern, replacement, text)
    # Redact before truncation so credential fragments cannot cross the
    # storage boundary as partial, unrecognizable tokens.
    return text[:max(0, int(limit))]


def _clean_sources(hits):
    out = []
    for hit in (hits or [])[:8]:
        if not isinstance(hit, dict):
            continue
        item = {}
        for key in ("title", "source", "book", "page", "pages", "subject", "score", "url", "chunk_id", "ref", "sid", "kind"):
            value = hit.get(key)
            if isinstance(value, (str, int, float)) and value != "":
                item[key] = _redact_text(value, 300) if isinstance(value, str) else value
        raw = hit.get("raw") or hit.get("text") or hit.get("content")
        if isinstance(raw, str) and raw.strip():
            item["excerpt"] = _redact_text(raw.strip(), 700)
        if item:
            out.append(item)
    return out


def _safe_meta(meta):
    if not isinstance(meta, dict):
        return {}
    allowed = {"provider", "model", "key_index", "http_status", "source_count", "count",
               "total", "part", "route", "intent", "subject", "kind", "cache",
               "providers", "source_titles", "reason"}
    clean = {}
    for key, value in meta.items():
        if key not in allowed:
            continue
        if isinstance(value, (str, int, float, bool)) or value is None:
            clean[key] = _redact_text(value, 300) if isinstance(value, str) else value
        elif isinstance(value, (list, tuple)):
            clean[key] = [_redact_text(x, 160) for x in value[:12]]
    return clean


def _sanitize_trace_row(row):
    """Scrub all free-text locations in old and new trace records."""
    if not isinstance(row, dict):
        return row
    for field, limit in (
        ("question", 6000), ("answer", 20000), ("channel", 30),
        ("subject", 100), ("kind", 80), ("provider", 160),
        ("current_stage", 120),
    ):
        value = row.get(field)
        if isinstance(value, str):
            row[field] = _redact_text(value, limit)

    events = row.get("events")
    if isinstance(events, list):
        safe_events = []
        for event in events:
            if not isinstance(event, dict):
                continue
            clean_event = dict(event)
            for field, limit in (("key", 60), ("label", 120), ("status", 20), ("detail", 700)):
                value = clean_event.get(field)
                if isinstance(value, str):
                    clean_event[field] = _redact_text(value, limit)
            if isinstance(clean_event.get("meta"), dict):
                clean_event["meta"] = _safe_meta(clean_event["meta"])
            safe_events.append(clean_event)
        row["events"] = safe_events[-_MAX_EVENTS:]

    stages = row.get("stages")
    if isinstance(stages, list):
        safe_stages = []
        for stage in stages:
            if not isinstance(stage, dict):
                continue
            clean_stage = dict(stage)
            for field, limit in (("key", 60), ("label", 120), ("status", 20), ("provider", 160)):
                value = clean_stage.get(field)
                if isinstance(value, str):
                    clean_stage[field] = _redact_text(value, limit)
            safe_stages.append(clean_stage)
        row["stages"] = safe_stages[-_MAX_EVENTS:]

    attempts = row.get("provider_attempts")
    if isinstance(attempts, list):
        safe_attempts = []
        for attempt in attempts[:100]:
            if not isinstance(attempt, dict):
                continue
            clean_attempt = {}
            for field in ("provider", "model", "reason", "status"):
                value = attempt.get(field)
                if isinstance(value, str):
                    clean_attempt[field] = _redact_text(value, 300)
            for field in ("key_index", "elapsed_ms", "part"):
                value = attempt.get(field)
                if isinstance(value, (int, float)) and not isinstance(value, bool):
                    clean_attempt[field] = value
            safe_attempts.append(clean_attempt)
        row["provider_attempts"] = safe_attempts

    sources = row.get("sources")
    if isinstance(sources, list):
        clean_sources = []
        for source in sources[:8]:
            if not isinstance(source, dict):
                continue
            clean_source = {}
            for field in ("title", "source", "book", "url", "chunk_id", "ref", "sid", "kind", "subject"):
                value = source.get(field)
                if isinstance(value, str):
                    clean_source[field] = _redact_text(value, 300)
            for field in ("page", "pages", "score"):
                value = source.get(field)
                if isinstance(value, (int, float)) and not isinstance(value, bool):
                    clean_source[field] = value
            excerpt = source.get("excerpt")
            if isinstance(excerpt, str):
                clean_source["excerpt"] = _redact_text(excerpt, 700)
            clean_sources.append(clean_source)
        row["sources"] = clean_sources
    return row


def _prune_history_if_due(now_monotonic=None):
    """Compact expired history at most hourly, never once per event."""
    global _LAST_PRUNE_MONOTONIC
    now_monotonic = time.monotonic() if now_monotonic is None else float(now_monotonic)
    with _LOCK:
        if now_monotonic - _LAST_PRUNE_MONOTONIC < _PRUNE_INTERVAL_SECONDS:
            return 0
        rows = _read_rows()
        kept = _trim_rows(rows)
        removed = len(rows) - len(kept)
        if removed:
            _write_rows(kept)
        _LAST_PRUNE_MONOTONIC = now_monotonic
        return removed


def _append_row(row):
    """Persist one completed trace as one JSONL append."""
    _PATH.parent.mkdir(parents=True, exist_ok=True)
    with _PATH.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")


def _new_event(key, label, status="ok", detail="", elapsed_ms=None, meta=None, part=None, total=None, seq=0):
    now = time.time()
    event = {
        "seq": seq,
        "key": _redact_text(key or "step", 60),
        "label": _redact_text(label or key or "خطوة", 120),
        "status": _redact_text(status or "unknown", 20),
        "detail": _redact_text(detail, 700),
        "at": _now_iso(now),
        "elapsed_ms": max(0, int(elapsed_ms)) if elapsed_ms is not None else None,
    }
    if part:
        event["part"] = part
        if total:
            event["total"] = total
    safe = _safe_meta(meta)
    if safe:
        event["meta"] = safe
    return event, safe, now

def begin_trace(question, channel="telegram", subject=""):
    now = time.time()
    trace_id = "Q-" + datetime.fromtimestamp(now, timezone.utc).strftime("%Y%m%d-%H%M%S") + "-" + secrets.token_hex(3)
    row = {
        "id": trace_id, "ts": now, "created_at": _now_iso(now), "updated_at": _now_iso(now),
        "question": _redact_text(question, 6000), "answer": "", "channel": _redact_text(channel, 30),
        "subject": _redact_text(subject, 100), "kind": "", "provider": "", "decision": "running",
        "status": "running", "current_stage": "استلام السؤال", "current_stage_key": "received",
        "elapsed_ms": 0, "events": [], "stages": [], "provider_attempts": [],
        "sources": [], "source_count": 0, "event_seq": 0,
    }
    with _LOCK:
        _RUNNING[trace_id] = row
    _CTX.trace_id = trace_id
    _CTX.started_at = now
    _CTX.part = None
    _CTX.total = None
    return trace_id

def set_trace_part(part=None, total=None):
    _CTX.part = int(part) if part else None
    _CTX.total = int(total) if total else None


def record_event(key, label, status="ok", detail="", elapsed_ms=None, meta=None):
    trace_id = getattr(_CTX, "trace_id", None)
    if not trace_id:
        return False
    part, total = getattr(_CTX, "part", None), getattr(_CTX, "total", None)
    with _LOCK:
        row = _RUNNING.get(trace_id)
        if row is None:
            return False
        row["event_seq"] = int(row.get("event_seq", 0) or 0) + 1
        event, safe, now = _new_event(
            key, label, status, detail, elapsed_ms, meta, part, total, row["event_seq"]
        )
        events = row.setdefault("events", [])
        events.append(event)
        if len(events) > _MAX_EVENTS:
            del events[:-_MAX_EVENTS]
        row["status"] = "running"
        row["current_stage"] = event["label"]
        row["current_stage_key"] = event["key"]
        row["updated_at"] = _now_iso(now)
        row["elapsed_ms"] = max(0, int((now - float(row.get("ts", now) or now)) * 1000))
        stages = row.setdefault("stages", [])
        stages.append({
            "key": event["key"], "label": event["label"], "status": event["status"],
            "elapsed_ms": event["elapsed_ms"], "provider": safe.get("provider", ""),
        })
        if len(stages) > _MAX_EVENTS:
            del stages[:-_MAX_EVENTS]
        if event["key"] in ("provider_attempt", "provider_model_attempt"):
            attempts = row.setdefault("provider_attempts", [])
            attempts.append({
                "provider": safe.get("provider", ""), "model": safe.get("model", ""),
                "key_index": safe.get("key_index"), "status": event["status"],
                "elapsed_ms": event["elapsed_ms"] or 0, "part": event.get("part") or 1,
                "reason": _redact_text(event["detail"], 300),
            })
            if len(attempts) > 100:
                del attempts[:-100]
    return True

def finish_trace(result=None, failed=False, channel="telegram", meta=None, started_at=None):
    trace_id = getattr(_CTX, "trace_id", None)
    if not trace_id:
        return False
    now = time.time()
    meta = meta if isinstance(meta, dict) else {}
    answer = ""
    if isinstance(result, tuple) and result:
        answer = result[0] if isinstance(result[0], str) else ""
    elif isinstance(result, str):
        answer = result
    sources = _clean_sources(meta.get("hits") if isinstance(meta.get("hits"), list) else [])
    provider = _redact_text(str(meta.get("prov") or "").strip(), 160)
    subject = _redact_text(str(meta.get("subject") or "").strip(), 100)
    kind = _redact_text(str(meta.get("kind") or "").strip(), 80)
    status = "error" if failed else ("ok" if answer.strip() else "empty")

    # Add the final event in memory; no read/modify/rewrite of historical JSONL rows.
    record_event(
        "final_answer", "النتيجة النهائية", status,
        "اكتمل مسار الإجابة" if answer.strip() else "لم ينتج جواب نصّي",
        max(0, int((now - (started_at or now)) * 1000)),
        {"provider": provider, "source_count": len(sources), "subject": subject, "kind": kind},
    )
    with _LOCK:
        row = _RUNNING.get(trace_id)
        if row is None:
            return False
        row.update({
            "answer": _redact_text(answer, 20000),
            "channel": _redact_text(channel or row.get("channel") or "", 30),
            "subject": subject or row.get("subject", ""),
            "kind": kind, "provider": provider,
            "decision": "error" if failed else ("answered" if answer.strip() else "review_required"),
            "status": "error" if failed else "complete",
            "current_stage": "اكتمل المسار" if not failed else "انتهى بخطأ",
            "current_stage_key": "complete" if not failed else "error",
            "updated_at": _now_iso(now),
            "elapsed_ms": max(0, int((now - float(row.get("ts", now) or now)) * 1000)),
            "sources": sources, "source_count": len(sources),
        })
        if not row.get("provider_attempts") and isinstance(meta.get("provider_attempts"), list):
            row["provider_attempts"] = _sanitize_trace_row({
                "provider_attempts": meta["provider_attempts"][:40]
            }).get("provider_attempts", [])
        try:
            _prune_history_if_due()
            _append_row(row)
        except OSError:
            return False
        _RUNNING.pop(trace_id, None)
    _CTX.trace_id = None
    _CTX.part = None
    _CTX.total = None
    return True

def append_trace(question, result=None, failed=False, channel="telegram", started_at=None, meta=None):
    begin_trace(question, channel, (meta or {}).get("subject", ""))
    return finish_trace(result, failed, channel, meta, started_at)


def list_traces(limit=100):
    limit = max(1, min(200, int(limit or 100)))
    now = time.time()
    with _LOCK:
        rows = _trim_rows(_read_rows(), now)
        rows.extend(dict(row) for row in _RUNNING.values() if now - float(row.get("ts", 0) or 0) < _RETENTION)
    rows.sort(key=lambda row: float(row.get("ts", 0) or 0), reverse=True)
    return [{
        "id": row.get("id"), "created_at": row.get("created_at"),
        "question": (row.get("question") or "")[:300], "subject": row.get("subject"),
        "provider": row.get("provider"), "decision": row.get("decision"),
        "elapsed_ms": row.get("elapsed_ms"), "source_count": row.get("source_count", 0),
        "status": row.get("status", "complete"), "current_stage": row.get("current_stage", ""),
        "event_count": len(row.get("events") or []), "channel": row.get("channel", "")}
        for row in rows[:limit]]

def get_trace(trace_id):
    trace_id = str(trace_id or "")[:64]
    if not trace_id.startswith("Q-"):
        return None
    now = time.time()
    with _LOCK:
        running = _RUNNING.get(trace_id)
        if running is not None:
            return dict(running)
        rows = _trim_rows(_read_rows(), now)
    for row in rows:
        if row.get("id") == trace_id:
            return row
    return None
