# Repository audit ledger

**Last reviewed:** 2026-12-17  
**Repository:** lkg75589-cyber/ustaz-bot  
**Reviewed main:** 13aee82e936305e31dceeb5b89b086cff7ac3418

This ledger separates confirmed defects from architectural risks and runtime facts that cannot be verified from GitHub alone. The latest tree contains 95 Git tree entries (85 file blobs); bot.py is still a 12,115-line monolithic runtime module.

## Confirmed findings and fixes on main

| ID | Severity | Finding | Current status |
|---|---|---|---|
| AUD-001 | Critical | Mini App quiz/review/challenge endpoints existed as Python functions but were not registered in the HTTP route tables. | Fixed in PR #77. Added a regression test comparing frontend API calls with backend route registration. |
| AUD-002 | High | Quiz results trusted client-supplied scores and wrong/fixed question lists; correct answers were sent to the browser before selection. | Fixed in PR #77. Attempts and answer keys are server-owned, selections are sequential/user-bound/one-use, and results/rewards are calculated on the server. |
| AUD-003 | High | Some authenticated Mini App routes did not apply the central user-ban check. | Fixed in PR #75. |
| AUD-004 | High | SQLite session pruning could leave an evicted session accepted from the in-memory cache. | Fixed in PR #75 by invalidating the session cache after login/pruning. |
| AUD-005 | Medium | Daily and weekly learning activity used the host timezone while reminders used Baghdad UTC+3. | Fixed in PR #76 with a shared Baghdad clock and midnight-boundary tests. |
| AUD-006 | Medium | Common Arabic biology terms (including Golgi/organelle wording) did not reliably resolve to biology. | Fixed in PR #74; later subject normalization also removes invisible format marks and normalizes Arabic keyboard variants. |
| AUD-007 | High | Stale curriculum answer caches could bypass current book-source and relevance checks. | Fixed in PRs #67–#69; curriculum cache paths remain restricted to current safe book evidence. |
| AUD-008 | Medium | Capacitor charging retrieval needed broader wording and explicit query/relevance trace coverage. | Fixed in PRs #69–#73. Seven search variants and book-source restrictions have regression coverage; live index contents still require a current server trace. |
| AUD-009 | Critical | A text question with no matching book passage (or a failed book search) returned before the configured AI provider chain could run. | Fixed in PR #85. The model now answers from general scientific knowledge when possible, with an explicit notice that the answer is not verified against the indexed student book and without invented citations. |
| AUD-010 | High | The review queue and SFT exporter accepted inconsistent privacy-field validation; monitoring summaries assumed all valid JSONL values were objects. | Fixed in PR #78. Nested personal identifiers are rejected and malformed/unexpected monitoring records are skipped safely. |
| AUD-011 | High | Benchmark evaluation and training loaders did not validate all input structures/types; malformed dashboard decisions could crash aggregate export. | Fixed in PR #80. Benchmark/prediction fields, training JSONL records, splits and hyperparameters are now validated. |
| AUD-012 | High | Question traces stored free-text fields, including questions, answers, provider details and source excerpts, without credential redaction. | Fixed in PR #88. Common credentials are redacted before truncation, and legacy stored rows are scrubbed when normal trace read paths load and rewrite them. Rotate any real credential previously exposed in an old trace; redaction does not revoke credentials. |
| AUD-013 | Medium | Dashboard exporter counted any failed provider attempt as a failed question-processing stage, even when a later provider answered successfully. | Fixed in PR #89. Request-stage errors and provider retry errors now have separate counters and labels. Existing published aggregate JSON must be regenerated to reflect the new semantics. |

## Structural risks and remaining work

| ID | Severity | Risk / gap | Recommended next verification |
|---|---|---|---|
| RISK-001 | High | bot.py remains a 12,115-line monolith with many responsibilities. | Extract one stable subsystem at a time behind compatibility and route tests; avoid a broad rewrite. |
| RISK-002 | High | The process-wide SQLite RLock is held for the full database context, serializing unrelated DB reads/writes across web workers. | Measure contention and transaction latency under realistic concurrent load before changing lock/connection design. |
| RISK-003 | High | The parallel educational-AI package is still an isolated foundation. bot.py does not call run_parallel_pipeline or the package provider adapters; the live answer path uses sequential provider fallback and stops on the first usable answer. | Decide how many providers may run in parallel, cost limits, timeout budget, privacy consent and evidence-voting rules before integration. |
| RISK-004 | High | Book-grounded retrieval is still not proven complete on the live host. General fallback can produce an answer without a matching textbook excerpt, but that answer is explicitly not book-verified. | Obtain a fresh private trace after Wispbyte updates; check subject, indexed edition/source ID, candidate counts, accepted passage/page and final source note. |
| RISK-005 | Medium | The public dashboard is a static aggregate file, not a live per-request stream. The current published file was generated 2026-12-15 and must be refreshed after the PR #89 metric semantics change. | Verify the host-side event file, publisher secret and latest commit timestamp; never publish private trace JSONL. |
| RISK-006 | Medium | CI checks Python compilation/unit tests, JS syntax, PWA inline JS and JSON, but does not run a real browser/Telegram HTTP end-to-end flow. | Add isolated HTTP integration tests for authentication, quiz attempts, admin trace access and key app interactions; add browser tests when a supported runner is available. |
| RISK-007 | Medium | Frontend templates contain many dynamic HTML insertion points. | Perform a source-to-sink review of untrusted text and confirm contextual escaping/DOMPurify coverage for each sink. |
| RISK-008 | Medium | Main runtime dependency versions in requirements.txt are not pinned. | Choose tested compatible ranges or a lock file and adopt a reproducible update process. |
| RISK-009 | Medium | Teacher-review, benchmark and LoRA tooling is not equivalent to a trained/deployed model. The benchmark guide says its dataset remains empty until human-verified cases exist; the live bot does not automatically train from chats. | Collect teacher-approved examples with page-level provenance, then benchmark a candidate model separately before any adapter deployment. |

## Open pull requests that still need deliberate review

- PR #52: textbook-edition safeguards from an old branch; do not merge directly without comparing and porting only still-valid changes.
- PR #6: older chat-workspace redesign; substantially out of date and requires a deliberate product/UI review.
- PR #82: additional subject-detection regression cases; test-only follow-up that can be ported to the current test file.
- PR #84: CI step-label wording only; cosmetic, not a functional fix.
- PR #86: regression cases for the two real question-trace examples; useful tests to port onto current main.

PRs #80, #88 and #89 are merged. PRs #83 and #87 were closed as superseded by the broader PR #88. Do not merge a stale branch solely because its historical CI run passed.

## Current published dashboard snapshot

The public aggregate file currently records 19 total questions, 3 questions with retrieved sources, 19 completed answers and 0 abstentions. Its timestamp is 2026-12-15 07:57:27 UTC. These are aggregate delivery/retrieval counters, not a correctness score. The old error count in that file used the pre-PR #89 definition and should not be interpreted as 19 failed student questions. Regenerate and publish the file before making comparisons using the new counters.

## Validation boundaries

- GitHub merge and CI success do not prove Wispbyte pulled the latest commit or that the Telegram bot is running it.
- The production SQLite database, indexed textbook chunks, .env values and Wispbyte logs were not accessible for this review.
- No secret/API key values belong in Git. Credential redaction is a defense-in-depth measure, not a substitute for rotating any real exposed key.
- Unit tests validate code paths and synthetic fixtures; they do not prove that a particular textbook passage exists in the live index or that a model's answer is factually correct.

## Audit workflow

1. Re-check current main, tree, PRs and Actions before each batch.
2. Mark a defect confirmed only when the code path or test demonstrates it; keep architectural concerns labelled as risks until measured.
3. Fix one coherent area per PR, add a regression test, run CI, inspect the diff and merge against the exact tested head SHA.
4. Validate production-only behavior with a fresh private question trace after the host updates.
