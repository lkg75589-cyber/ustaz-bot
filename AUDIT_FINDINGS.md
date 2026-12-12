# Repository audit ledger

**Audit date:** 2026-12-01  
**Repository:** `lkg75589-cyber/ustaz-bot`  
**Default branch:** `main`

This is a living findings register, not a claim that every possible defect has been proven absent. The repository tree contained 88 tracked entries when inventoried. The audit prioritizes runtime paths, security boundaries, curriculum retrieval, Mini App API wiring, data integrity, time handling, and CI. Binary assets and deployment-only state cannot be meaningfully reviewed as source code.

## Confirmed findings and status

| ID | Severity | Finding | Status |
|---|---|---|---|
| AUD-001 | Critical | The Mini App called five quiz/review/challenge endpoints that existed as Python functions but were absent from the HTTP route registries: `/api/challenge`, `/api/quiz`, `/api/review`, `/api/quiz_result`, `/api/challenge_result`. | Fix proposed in PR #77; CI pending. A route-registration regression test has been added. |
| AUD-002 | High | Quiz and daily-challenge result handlers trusted client-supplied score, subject, wrong-question and fixed-question lists. The initial question payload also exposed the correct option index. | Fix proposed in PR #77: server-held attempts, per-question locked selections, answer key withheld until selection, server-calculated results and one-time consumption. CI pending. |
| AUD-003 | High | The authenticated Mini App dispatcher did not centrally reject banned users on every API route. | Fixed and merged in PR #75; 258 tests and all CI stages passed. |
| AUD-004 | High | Login session pruning could remove old sessions from SQLite while their in-memory identity remained valid until cache expiry. | Fixed and merged in PR #75 by invalidating the session cache after session creation/pruning; 258 tests and all CI stages passed. |
| AUD-005 | Medium | Learning-day calculations used host-local `datetime.now()`, while reminders used Baghdad UTC+3. This could shift streak, weekly and daily boundaries on a European host. | Fixed and merged in PR #76; 258 tests and all CI stages passed. |
| AUD-006 | Medium | Biology subject inference did not recognize common cell-organelle terms such as Golgi apparatus, so clear biology questions could ask students to choose a subject. | Fixed and merged in PR #74 with Arabic terminology and regression tests; CI passed. |
| AUD-007 | High | Older cached curriculum answers could bypass current source retrieval and relevance checks for scientific subjects. | Fixed previously in PR #67; CI passed. Continue monitoring real traces after server update. |
| AUD-008 | Medium | Capacitor charging retrieval used too few phrase variants and overly literal relevance checks. | Expanded in PR #69; CI passed. Live textbook-index coverage still requires trace verification. |
| AUD-009 | Critical | `_ask_one()` stopped every text-based curriculum question before `llm()` whenever textbook retrieval returned no matching excerpt or the index failed. This contradicted the flexible answer mode and made an otherwise working AI provider appear completely unresponsive. | Fixed on `fix/restore-model-answer-fallback-20261212`: text questions now reach the model with an explicit no-source instruction and a transparent source caveat. Regression tests cover no-match, unknown subject, and search-error paths. Awaiting CI and a live deployment test. |

## Confirmed structural risks that still need work

| ID | Severity | Risk | Next verification |
|---|---|---|---|
| RISK-001 | High | `bot.py` is a large monolithic module (roughly 12k lines), increasing coupling and regression risk. | Map module responsibilities and extract small stable subsystems behind compatibility tests; do not split blindly. |
| RISK-002 | High | The SQLite context manager holds a process-wide database lock for the entire connection context. With many HTTP workers this serializes unrelated reads and writes, potentially limiting throughput. | Build a concurrency/latency benchmark and test transaction behavior before changing locking. |
| RISK-003 | Medium | Broad `except Exception` handlers are numerous. Some intentionally provide graceful fallbacks; others may conceal data or state failures. | Review by call path and log/return behavior; do not mechanically replace them. |
| RISK-004 | Medium | The front end has many dynamic HTML insertion sites. Markdown rendering uses DOMPurify, but every HTML sink needs source-to-sink review. | Trace untrusted values through templates and verify escaping/sanitization per sink. |
| RISK-005 | Medium | Runtime dependency versions are not fully pinned. | Check compatibility constraints, deploy reproducibly, and pin tested versions with a safe update policy. |
| RISK-006 | Medium | CI currently covers Python compilation/unit tests, JavaScript syntax, inline PWA JavaScript syntax and JSON validity, but not a full browser interaction or HTTP end-to-end run. | Add lightweight integration tests for route dispatch, session lifecycle, quiz flow and critical UI actions. |
| RISK-007 | Medium | Open historical PRs #52 and #6 are based on old branch points and are not safely mergeable as-is. | Review their useful changes individually and port only still-valid patches onto current main. |

## Validation boundaries

- A successful GitHub merge proves repository state changed; it does not prove Wispbyte pulled the update or that the live Telegram bot is running it.
- The live SQLite database, indexed 2027 textbooks, environment variables, and Wispbyte process logs were not accessible during this repository audit.
- No secret values or API keys should be committed to resolve deployment or model-provider issues.
- Each proposed code change must pass CI and a targeted regression test. Live behavior must then be checked with a fresh private question trace or an explicit Telegram test.

## Audit workflow

1. Re-check the repository tree and changed files before each batch.
2. Record only reproducible defects as confirmed findings; label architectural concerns as risks until measured.
3. Fix one coherent area per PR, add a regression test, run CI, inspect the diff, then merge using the expected head SHA.
4. Update this ledger when a finding is fixed or reclassified.
