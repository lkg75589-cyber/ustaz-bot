"""Bounded parallel educational reasoning pipeline."""
from __future__ import annotations
import concurrent.futures, hashlib, json, time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Callable, Iterable

@dataclass
class StageResult:
    name: str
    status: str
    elapsed_ms: int
    evidence_count: int = 0
    detail_code: str = ""

@dataclass
class ModelResult:
    provider: str
    status: str
    elapsed_ms: int
    answer: str = ""
    error_code: str = ""

@dataclass
class PipelineResult:
    request_id: str
    stages: list[StageResult] = field(default_factory=list)
    models: list[ModelResult] = field(default_factory=list)
    decision: str = "review_required"
    answer: str = ""
    reasons: list[str] = field(default_factory=list)

def _timed_stage(name: str, fn: Callable[[], Any]):
    started = time.monotonic()
    try:
        value = fn()
        count = len(value) if isinstance(value, (list, tuple, dict)) else 0
        return StageResult(name, "ok", int((time.monotonic()-started)*1000), count), value
    except Exception:
        return StageResult(name, "error", int((time.monotonic()-started)*1000), 0, "stage_error"), None

def _call_provider(name: str, fn: Callable[[str], str], question: str) -> ModelResult:
    started = time.monotonic()
    try:
        answer = fn(question)
        if not isinstance(answer, str) or not answer.strip():
            return ModelResult(name, "empty", int((time.monotonic()-started)*1000), error_code="empty_response")
        return ModelResult(name, "ok", int((time.monotonic()-started)*1000), answer=answer.strip())
    except Exception:
        return ModelResult(name, "error", int((time.monotonic()-started)*1000), error_code="provider_error")

def run_parallel_pipeline(question: str, *, stages: dict[str, Callable[[], Any]], providers: Iterable[tuple[str, Callable[[str], str]]] = (), timeout: float = 18.0, max_workers: int = 8, audit_path: str | Path | None = None) -> PipelineResult:
    if not isinstance(question, str) or not question.strip(): raise ValueError("question must be a non-empty string")
    if not 1 <= max_workers <= 12: raise ValueError("max_workers must be between 1 and 12")
    request_id = hashlib.sha256((str(time.time_ns()) + question).encode()).hexdigest()[:16]
    result = PipelineResult(request_id=request_id)
    tasks = {}
    started = time.monotonic()
    pool = concurrent.futures.ThreadPoolExecutor(max_workers=max_workers)
    try:
        for name, fn in stages.items(): tasks[pool.submit(_timed_stage, name, fn)] = ("stage", name)
        for name, fn in list(providers): tasks[pool.submit(_call_provider, name, fn, question)] = ("model", name)
        try:
            for future in concurrent.futures.as_completed(tasks, timeout=timeout):
                kind, name = tasks[future]
                try: value = future.result()
                except Exception: value = None
                if kind == "stage":
                    stage, _payload = value if value else (StageResult(name, "error", 0, detail_code="stage_error"), None)
                    result.stages.append(stage)
                else: result.models.append(value or ModelResult(name, "error", 0, error_code="provider_error"))
        except concurrent.futures.TimeoutError: pass
        finally:
            for future, (kind, name) in tasks.items():
                if not future.done():
                    future.cancel()
                    if kind == "stage": result.stages.append(StageResult(name, "timeout", int(timeout*1000), detail_code="timeout"))
                    else: result.models.append(ModelResult(name, "timeout", int(timeout*1000), error_code="timeout"))
    finally:
        # Do not let the executor context manager wait for slow providers after
        # the pipeline deadline. Running calls remain bounded by their own HTTP
        # timeout; queued work is cancelled immediately.
        pool.shutdown(wait=False, cancel_futures=True)
    result.stages.sort(key=lambda x: x.name); result.models.sort(key=lambda x: x.provider)
    usable = [m for m in result.models if m.status == "ok" and m.answer.strip()]
    distinct = {" ".join(m.answer.split()) for m in usable}
    if len(distinct) == 1 and usable:
        result.answer = usable[0].answer; result.decision = "candidate_for_review"
    elif len(distinct) > 1:
        result.decision = "conflict_review"; result.reasons.append("provider_disagreement")
    else: result.reasons.append("no_usable_provider_answer")
    if any(s.status != "ok" for s in result.stages): result.reasons.append("incomplete_reasoning_stages")
    if time.monotonic() - started > timeout: result.reasons.append("pipeline_timeout")
    if audit_path: _append_audit(audit_path, result, question)
    return result

def _append_audit(path, result, question):
    target = Path(path); target.parent.mkdir(parents=True, exist_ok=True)
    row = {"request_id": result.request_id, "question_sha256": hashlib.sha256(question.encode()).hexdigest(), "decision": result.decision, "stage_status": {s.name:s.status for s in result.stages}, "provider_status": {m.provider:m.status for m in result.models}, "reason_codes": result.reasons, "created_at": int(time.time())}
    with target.open("a", encoding="utf-8") as stream: stream.write(json.dumps(row, ensure_ascii=False) + "\n")

def summarize_events(path):
    totals = {"requests": 0, "candidate_for_review": 0, "conflict_review": 0, "review_required": 0}
    stages, providers = {}, {}
    source = Path(path)
    if not source.exists():
        return {"totals": totals, "stages": stages, "providers": providers}

    with source.open(encoding="utf-8") as stream:
        for line in stream:
            try:
                row = json.loads(line)
            except (json.JSONDecodeError, TypeError):
                continue
            # JSONL can contain valid scalar/list JSON as well as malformed or partial records.
            if not isinstance(row, dict):
                continue
            totals["requests"] += 1
            decision = row.get("decision", "review_required")
            if isinstance(decision, str):
                totals[decision] = totals.get(decision, 0) + 1

            for key, bucket in (("stage_status", stages), ("provider_status", providers)):
                values = row.get(key)
                if not isinstance(values, dict):
                    continue
                for name, status in values.items():
                    if not isinstance(name, str) or not isinstance(status, str):
                        continue
                    counts = bucket.setdefault(name, {})
                    counts[status] = counts.get(status, 0) + 1

    return {"totals": totals, "stages": stages, "providers": providers}
