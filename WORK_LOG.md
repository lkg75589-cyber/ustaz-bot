## 2026-12-17 — Add read-only textbook library diagnostics

- **Owner goal:** Stop repeating code-only fixes without verifying the live textbook library that the student-facing retrieval path depends on.
- **Gap:** GitHub tests can verify subject routing and SQLite search behavior with fixtures, but the Wispbyte production database is not accessible through this session. Therefore the actual book coverage, page indexing and source metadata remain unverified.
- **Tool added:** `tools/audit_textbook_library.py` opens the configured SQLite database in read-only URI mode and enables `PRAGMA query_only`. It reports book counts, chunk/page coverage, empty chunks, books with no chunks, orphan chunks, missing edition/page metadata and subject mismatches. It does not emit chunk contents, student questions, answers or student IDs.
- **Tests:** Added synthetic SQLite tests for missing books, empty chunks, orphan chunks, subject mismatch, JSON output, missing database behavior and unchanged database contents.
- **Usage:** `python tools/audit_textbook_library.py --database teacher_bot.sqlite3` (add `--json` for machine-readable output).
- **CI:** PR #97 GitHub Actions run [49970146583](https://github.com/lkg75589-cyber/ustaz-bot/actions/runs/49970146583) passed Python compilation, full unit-test discovery, JavaScript syntax, extracted PWA JavaScript syntax and JSON asset validation.
- **Boundary:** The audit tool is not yet in `main` or deployed. It must be merged and then run against a backup or the live database in read-only mode before we can state which subjects/books are actually indexed. No production database or hosting settings were accessed or modified.

## 2026-12-17 — Re-audit after owner updates and merged follow-up repairs

- Repository main advanced to 13aee82e936305e31dceeb5b89b086cff7ac3418. The latest tree has 95 Git tree entries (85 file blobs); bot.py remains a 12,115-line monolith.
- Later fixes already on main include PR #79 (daily challenge initialization changed to POST), PR #85 (restore model answer generation when textbook retrieval misses, with an explicit general-knowledge/unverified-source notice), and Arabic subject normalization for invisible format marks and Persian keyboard letters.
- Merged during this review: PR #80 (benchmark/evaluation/training input validation and robust aggregate export) as c947682d63ef0a5f86421a954e11908d0816a6bb; PR #89 (separate provider retry failures from request-stage errors) as 8c17aa52e4df149581c1b3fb6243911f66de92fe; PR #88 (redact credentials in traces and sanitize legacy stored trace rows) as 13aee82e936305e31dceeb5b89b086cff7ac3418.
- CI: PR #89 passed all checks with 297 unit tests. PR #88 passed all checks with 298 unit tests. A post-merge main run was triggered after PR #88 and was still in progress when this log entry was prepared.
- Security note: trace redaction now covers common OpenAI/OpenRouter, Groq, Google, GitHub, AWS, JWT and Telegram token patterns, sanitizes existing trace rows when normal read paths load and rewrite them, and tests the behavior. This cannot revoke credentials exposed before the fix; rotate any real credential discovered in old logs.
- Dashboard semantics: the older published aggregate (generated 2026-12-15 07:57:27 UTC) showed 19 questions, 3 with sources and 19 completed answers. Its old error counter included any provider retry failure, even if another provider later succeeded. PR #89 separates provider errors from request-stage errors; the public metrics JSON must be regenerated/published before interpreting the new counters.
- Architecture gap: the parallel educational AI package remains isolated; the live bot.py path does not call it and still uses sequential provider fallback. Integration needs an explicit decision on costs, privacy, timeout budgets and evidence arbitration.
- Remaining production verification: GitHub and CI were available; Wispbyte, its production SQLite index, runtime .env, Telegram bot and private live traces were not. No live server deployment or textbook-index completeness is claimed.
- Open work: historical PRs #52 and #6 need separate review; #82 and #86 contain useful tests to port; #84 is a cosmetic CI step-label change. PRs #83/#87 were closed as superseded by PR #88.
- Follow-up: obtain a fresh private trace for “كيفية شحن المتسعة” and “عرف جهاز كولجي” after the server updates. Check the source edition, candidate counts, accepted passage/page, provider used and final student-visible source note.

## 2026-12-12 — Restore AI answer generation when textbook retrieval misses

- **Reported symptom:** The student-facing bot was not answering questions. Repository review found that `_ask_one()` returned a textbook-missing message before reaching `llm()` whenever a typed question had no matching indexed-book passage or the book search failed.
- **Policy contradiction:** The global/system answer instructions allowed a transparent scientific fallback, but `TEXTBOOK_POLICY` and the early-return gate forbade it. The model provider chain was therefore bypassed for precisely the no-hit cases where a fallback was needed.
- **Fix:** Removed the no-hit early return. Typed questions now continue through context assembly and the configured provider chain. The model is explicitly told not to claim textbook provenance or invent citations/pages when no excerpt is found; the final response receives a source note explaining why it is not verified against the indexed student book. Image questions retain their image-specific constraints.
- **Provider diagnostics:** When no provider API key is configured, the runtime now records a direct configuration error instead of an empty generic failure. Students receive a safe actionable notice; owners can still see the detailed error via the existing owner path.
- **Cache safety:** The existing curriculum cache conditions still require matching book hits before storing/reusing a textbook-grounded curriculum answer. No source-free model answer is stored as a verified book answer.
- **Regression coverage:** Updated textbook retrieval tests to assert that no-hit, missing-subject and index-failure notes do not block model generation; added provider diagnostics tests for absent keys and redaction of raw provider errors.
- **Validation boundary:** Changes are on a separate fix branch and require CI before merge. GitHub access does not include Wispbyte logs, live environment variables/API keys, or the deployed SQLite index. A passing test run will validate code paths, not prove that the live Telegram service is updated or its provider credentials work.
- **CI:** Pull request #85 merged as `ddebe5e006f45ee040c754b4c4b8508995851411`. GitHub Actions run #595 (`48938209053`) passed: Python compilation, full unittest discovery, JavaScript syntax, extracted PWA JavaScript syntax, and JSON asset validation.
- **Production status:** GitHub `main` now contains the fix. No Wispbyte process, live Telegram message, provider keys, or deployed SQLite database was accessible here. After the host updates, verify `/ai status` and send one ordinary text question; passing CI alone does not prove the live provider credentials or deployment are healthy.

## 2026-12-01 — Block stale cached answers and make capacitor retrieval auditable

- **Owner-provided incident:** Reviewed trace `Q-20261201-041029-0995ef` for «كيفية شحن المتسعة». It showed a 0.5-second answer served directly from the old answer cache, with a page-37 end-of-chapter dielectric question as its only source. The cached response then introduced unsupported numerical values and calculations. This was a cache-bypass failure, not evidence that page 37 explained charging.
- **Cache safety:** PR #67 merged as `2f0b0822a78fd3645f8657255eeb57ef76d8d6bc`. Exact and similar-answer cache paths are bypassed for all configured sixth-scientific curriculum subjects, forcing current textbook retrieval. PR #68 separately made cache use fail closed when the study subject cannot be identified; PR #69 retained that guard.
- **Capacitor retrieval:** PR #69 merged as `29c67e1b81ff759fd9ca1bc9b3e8d9754c8a9b39`. The physics-specific search now tries seven phrasings covering capacitor/condenser wording, plate connection, battery poles, voltage source and charge accumulation. The relevance gate requires evidence of the charging action and continues to reject discharge, antenna/resonance and dielectric end-of-chapter passages. No textbook wording or page number was added to production data.
- **End-to-end retrieval regression:** PR #70 merged as `068ce0f908134e96d2a04195c1c5aeaf8606da30`. Its synthetic test verifies that all seven query variants are actually executed, every search is restricted to the latest eligible physics student-book source ID, and duplicate results are collapsed before the relevance gate. The synthetic passage is test fixture data, not a claimed textbook quotation.
- **Private trace detail:** PR #71 merged as `cc77c0b923267a58e36ca4ef6d5f06f8e52a75c1`. Owner-only traces now record each executed capacitor query variant, its raw result count, and the counts after deduplication and the charging-relevance filter. The existing trace UI renders event details generically; the events remain in the private server trace store, not the public aggregate GitHub Pages metrics.
- **CI:** PR #69 run [46585720698](https://github.com/lkg75589-cyber/ustaz-bot/actions/runs/46585720698) passed. PR #70 run [46589746610](https://github.com/lkg75589-cyber/ustaz-bot/actions/runs/46589746610) passed all 250 tests and syntax/JSON checks. PR #71's first run exposed a test-double signature error when the trace helper received keyword metadata; the test double was corrected. Fresh PR run [46590145568](https://github.com/lkg75589-cyber/ustaz-bot/actions/runs/46590145568) passed all 250 tests, and post-merge main run [46590300183](https://github.com/lkg75589-cyber/ustaz-bot/actions/runs/46590300183) also passed all 250 tests and the JavaScript/PWA/JSON checks.
- **Open PR audit:** PR #52 (textbook-edition safeguards) remains open but diverged from main by 92 ahead / 75 behind and is not mergeable. PR #6 (older chat-workspace redesign) remains open but diverged by 14 ahead / 212 behind and is not mergeable. Neither was merged or closed; both require deliberate rebase and review before any further action.
- **Production boundary:** GitHub main and CI are updated, but Wispbyte and its SQLite index were not accessed or restarted, and no live Telegram answer was tested. CI fixtures cannot prove that the current physics PDF is present or that its charging explanation is indexed on the server. The owner must run `/update`, ask «كيفية شحن المتسعة» again, and provide the new private trace so the actual indexed source and final answer can be checked.

## 2026-11-30 — Final validation of catalogue and edition safeguards

- **CI result:** GitHub Actions run [46427350362](https://github.com/lkg75589-cyber/ustaz-bot/actions/runs/46427350362) passed on code commit `ceb1feb5ac80ba656bbe7180cd01a4b741303984`.
- **Checks passed:** Python compilation, all 184 unit tests, JavaScript syntax for `world.js` and the extracted Mini App script, and JSON validation for the project assets.
- **Edition-year cases covered:** The PDF importer accepts a 2026–2027 cover for the 2027 manifest, rejects a 2025–2026 cover registered as 2027, and accepts the same current year pair when written with Arabic-Indic digits.
- **Deployment boundary unchanged:** GitHub `main` has the updates; no Wispbyte restart, database import, or live sync has been performed.

## 2026-11-30 — Reject PDFs whose printed edition year conflicts

- **Risk addressed:** Matching a textbook's subject and page count alone can allow an older PDF to pass when the previous edition has the same physical length.
- **Importer safeguard:** The PDF validator now inspects the first five pages for an explicitly printed academic-year pair (for example, 2025–2026). When such a pair exists, its ending year must match the manifest year. If no year pair is printed, existing subject and page-count validation remains in force rather than guessing.
- **Regression tests:** Added acceptance for a matching 2026–2027 cover and rejection for a 2025–2026 cover registered as 2027.
- **Safety:** This validation applies during PDF import only; no existing indexed content was changed and no live sync was started.

## 2026-11-30 — Cross-check current sixth-science catalogue records

- **Independent catalogue check:** Revisited the current catalogue pages and opened the linked Google Drive records for all seven direct candidates. The Drive IDs in the code manifest match the files linked by the source pages for physics (284 pages), chemistry (288), biology (228), Islamic education (164), English student book (143), and Arabic parts 1 and 2 (164 and 112 pages).
- **Edition evidence:** Current records identify the direct candidates as 2026–2027/2027 editions. Chemistry's current page was updated 25/10/2026; biology and physics pages report the same 2026–2027 edition; English student book and both Arabic parts have matching current catalogue entries. Manahijuna's 15–16 November 2026 records independently repeat the current page counts for chemistry, biology, Islamic education, English student book, and the two Arabic volumes.
- **Provenance metadata:** Added a second catalogue page and `catalog_checked_on=2026-11-30` to each direct manifest record. Added a regression test requiring this provenance to remain recorded.
- **Pending remains pending:** The current mathematics candidate (140 pages) and new French candidate (173 pages) still route through Telegram/TeraBox; TeraBox redirects could not be followed in the available retrieval environment. English activity remains pending because catalogue counts conflict (188/191/195). English literature (29 pages) and its activity book (24 pages) also remain pending until their actual PDFs can be checked.
- **Verification boundary:** These checks confirm catalogue metadata and that Google Drive IDs match the links published on those pages; they do not establish that the PDF bytes have been downloaded, visually checked, or imported. The live Wispbyte server and SQLite database were not accessed, and no live sync was started.
- **Validation:** GitHub Actions must pass the added provenance test before this batch is treated as validated.

# Work Log — Ustaz Bot

## 2026-11-30 — Quarantine mismatched mathematics and legacy French editions

- **Mathematics edition correction:** Removed the old 240-page Google Drive candidate from automatic direct sync. The newer 2026–2027 catalogue record updated 04/10/2026 describes a 140-page, 18.3MB student book and links to Telegram/TeraBox, not a verifiable direct PDF. It is now a pending candidate with the source page and TeraBox URL recorded; no import is claimed.
- **Stale-source protection:** Added source-page-count metadata to retrieval results, book inventory and question-bank selection/audit. For the math 2027 edition, a source is eligible only when its indexed coverage is at least 80% of the 140-page catalogue count and no more than 142 pages. A previously indexed 240-page source is therefore excluded from normal book answers and question-bank paths. The configured 2-page OCR batches remain unchanged.
- **Cache invalidation:** Bumped the curriculum profile from v3 to v4 so cached answers created before the page-count correction are not reused.
- **French correction retained:** The 80-page French file remains classified as the old curriculum and is excluded. The 173-page new-curriculum candidate (2025) remains pending because its available Telegram/TeraBox route is not a direct PDF source the importer can safely verify.
- **English pending candidates:** Kept the English activity book pending because source catalogues report 188, 191 and 195 pages; the English literature and literature-activity candidates are recorded as 29 and 24 pages respectively but remain pending because their download routes are Telegram/TeraBox rather than verified direct PDFs.
- **Current manifest:** Seven direct-download candidates remain (physics, chemistry, biology, Islamic, English student book and the two Arabic volumes). Mathematics and French are present as pending candidates, not downloadable books. This is a source manifest, not proof that the books are imported into the live SQLite database.
- **Regression coverage:** Added tests that reject a 240-page maths source for the current 140-page edition, accept a complete/80%-covered 140-page index, and keep page metadata in search, question-bank and audit queries. Updated the SQLite fallback-search fixture for the real `sources.pages` schema.
- **Validation:** GitHub Actions run `46425257689` passed on `main` commit `2591f65471d55a1939d5a0f0e6b1a7b9fb53fb0e`: Python compilation, all 180 unit tests, JavaScript syntax, Mini App JavaScript and JSON validation.
- **Production boundary:** No Wispbyte process or SQLite database was accessed, no live sync was started, and no PDF was downloaded or indexed in production. The source code and verified tests are on GitHub only.

## 2026-11-30 — Remove the fixed 2027 textbook gate and select editions per subject

- **Reported correction:** The owner clarified that 2027 is not a required edition year. The system must use the latest official/verified edition available for each subject independently; different subjects and volumes may have different edition years.
- **Retrieval policy:** Replaced the 2027-only classifier with explicit edition-year parsing from the source metadata (preferred) or title. Unknown edition years remain ineligible. Added a per-subject latest-edition selector so answers do not mix an older indexed book when a newer indexed edition exists for that same subject. Arabic-Indic year digits and academic-year ranges are normalized.
- **Affected study paths:** Textbook retrieval, the book catalogue, and question-bank selection/audit now use the latest indexed edition per subject. The curriculum profile was bumped so old cached answers are not reused under the previous fixed-year policy.
- **Sync metadata:** Renamed the official candidate manifest to remove its global 2027 implication, added an explicit year field to each book entry, and made temporary/final source records persist that item's own year. The existing nine direct-download candidates still currently carry 2027 metadata; this code change does not claim that every one is independently confirmed as the newest official edition. Three English activity/literature items remain pending because a verifiable direct PDF link is not recorded.
- **Resource correction:** The importer had a configured two-page default but shadowed it with a separate four-page constant. It now uses the configured `BOOK_SYNC_BATCH_PAGES` value (currently two) and reports that batch size accurately.
- **Tests and documentation:** Updated regression tests to cover mixed edition years by subject, explicit per-item sync years, and the new curriculum profile. Updated README study-path documentation.
- **GitHub changes:** `bot.py` commits `ed1bcbb` and `d973198`; regression-test commits `8f7bd11`, `9e00736`, `0267fe8`, and `30c9ed3`; README commit `f660ea9`; work-log commits `284dd50` and `1bfa3e0`.
- **Validation:** GitHub Actions run #398 (`46419902092`) passed on final main commit `30c9ed35cf9ab6aec5ce5b88de202f8dc10eacf3`: Python compilation, all 177 unittest cases, JavaScript syntax, extracted Mini App JavaScript, and JSON validation all passed. Two legacy test expectations were updated to assert the new latest-edition filter.
- **External source audit:** Public textbook catalogues show conflicting page-count claims for some 2026–2027 books (for example, mathematics and biology differ between catalogues). Current manifest values were not overwritten based only on catalogue snippets; inspect the actual PDF cover and physical page count before replacing any item. The English activity/literature entries still need a verified downloadable file.
- **Deployment boundary:** Final code and tests are committed to GitHub `main`. No Wispbyte process or production SQLite database was accessed, no live book import or host restart was performed, and live hosting is not yet confirmed updated.

## 2026-11-28 — Restore bottom navigation and constrain the mobile viewport

- **Reported issue:** The bottom tabs were missing, and the home page scrolled as one oversized document instead of keeping the app shell stable within the phone viewport.
- **Root causes found:** `render()` unconditionally set the bottom navigation element `#tabs` to hidden, despite the existing five-tab `TABS` configuration. The screen content had no dedicated bounded scrolling region.
- **Changes made:** Render the five existing navigation tabs and mark the current tab active; hide them only on immersive views (chat, quiz, video watch, and world). Wrap page content in a flex child with independent vertical scrolling. Constrain the app shell to the dynamic viewport, keep the header fixed, and size the chat view to its available region.
- **Files changed:** `index.html`.
- **Validation performed:** Source inspection confirmed the unconditional tab hiding and absence of a bounded content region. The CI workflow is configured to run on pull requests and pushes to `main`; its result for this merge is being checked. Physical Android/Telegram testing remains pending.
- **Deployment status:** PR #10 merged into `main` as commit `a625efcdbf53b99463c984a5d68d8f0a435cddaf`. The running bot has not yet been confirmed updated.
- **Next steps:** Verify CI, trigger the bot's GitHub self-update, and test the navigation and viewport on the user's Android device.
 
This file records development work performed on the repository. Each entry distinguishes code changes from validation and deployment status.

## 2026-11-28 — Make optional startup requests non-fatal

- **Reported issue:** The Mini App displayed a generic request failure and did not reliably finish opening.
- **Changes made:** In `index.html`, made chat-list and saved-history loading non-fatal so the core app can continue with a fresh local chat if those optional requests fail. In `bot (11).py`, made game-state and tile loading non-fatal during `/api/init`, while logging failures for diagnosis.
- **Files changed:** `index.html`, `bot (11).py`.
- **Deployment status:** PR #8 was merged into `main` as commit `fbe3115ef7b46cf1da27e5f8b6345c3b76ff178f`. Runtime verification was not available at merge time.
- **Validation status:** The GitHub Actions status was not confirmed for this change; the live server was not directly tested.

## 2026-11-28 — Restore the home dashboard as the app's default screen

- **Reported issue:** The Mini App opened directly into the empty "Ask the Teacher" chat screen. The chat screen is intended to open only when the user chooses the chat action.
- **Root cause found:** The frontend state initialized with `S.view: 'chat'`. Both the browser/back-navigation fallback and the Android back-button fallback also returned to `chat`, even though the app's home dashboard is implemented as `vHome()`.
- **Changes made:** Set the initial view to `home`; changed the navigation fallback in `back()` and `stepBack()` to return to `home`. Kept the explicit `newChat()` and "اسأل الأستاذ" action targeting `chat`, so chat remains an intentional, separate destination.
- **Files changed:** `index.html`.
- **Validation performed:** Verified all three expected source fragments existed before replacement. GitHub Actions CI run #57 completed successfully. No browser/device integration test or live-server test has been run yet.
- **Deployment status:** PR #9 was merged into `main` as commit `085456dc07492874f4f939f1ff7ddb41337d37ff`. The running bot has not yet been confirmed updated.
- **Next steps:** Trigger the bot's GitHub self-update with `/update`, then verify the home screen on a device.

## 2026-11-28 — Architecture and feature audit (review only)

- **Scope reviewed:** `README.md`, `bot (11).py` (511 KB; approximately 659 top-level functions), `index.html` (333 KB; approximately 160 top-level functions), `world.js`, `requirements.txt`, `.env.example`, `.github/workflows/ci.yml`, `atlas.json`, and `stickers.json`.
- **Existing capabilities confirmed:** Telegram bot + PWA; SQLite with WAL and FTS5 fallback; book ingestion/chunk search and source references; multi-provider LLM failover/circuit breakers/cache; reviewed question bank; quizzes and daily challenge; focus, reminders, cards, exams/plans; admin/content contribution; YouTube; social rooms/friends; farm/world game; Telegram Mini App HMAC and device sessions; bounded HTTP worker pool and GitHub self-update.
- **Important operational findings:** Question-bank worker is deliberately idle until enabled by the owner; daily challenge requires at least five published questions in one subject. Database access is serialized by a process-wide re-entrant lock. The updater applies a fixed allowlist of runtime files and restarts after changes. CI configuration references a `tests/` directory and `tests/test_auth.py`, but fetching that expected test file from `main` returned 404; verify/repair the test suite before trusting CI. The expected `.github/workflows/build-apk.yml` path was not found, although README documents a Build APK workflow; locate the actual workflow file before relying on that procedure.
- **Recommendations (not implemented):** (1) restore reliable automated tests and add API/database/AI retrieval regression tests; (2) improve Arabic textbook retrieval, answer citations and abstention when sources are weak; (3) build a student learning loop linking mistakes, spaced repetition, flashcards, quizzes and study plans; (4) add admin health/coverage metrics for books and question-bank publication; (5) modularize the large bot/frontend files incrementally; (6) stage, verify and roll back self-updates atomically; (7) add privacy-aware observability and operational health checks; (8) connect social/game rewards to real study activity without letting gamification distract from learning.
- **Validation:** Static source review only. No runtime, database, load, Android-device, or live AI-provider tests were performed as part of this audit.
- **Code changes:** None. This entry records findings and a proposed roadmap only.

## 2026-11-28 — Product scope decision: student-first, no teacher accounts for now

- **Owner direction:** Build the full integrated educational platform, prioritizing the AI teacher, with careful incremental delivery and tests after each change.
- **Scope clarification:** Do not add human-teacher profiles, teacher registration, teacher marketplace, teacher-to-student contact, or teacher-facing features at this stage. The product is student-first: students use the AI teacher and learning tools. Keep owner/admin controls for operating and moderating the platform; these are not teacher accounts.
- **Community direction:** Any future social/community features should be designed around students unless the owner explicitly changes this decision.
- **Implementation status:** Product decision recorded only; no feature code changed in this entry.

## 2026-11-28 — Pause student quizzes and daily challenges

- **Owner request:** Remove student-facing tests for now while continuing to develop the platform with the AI teacher as the first priority.
- **Frontend changes:** Removed the home-screen "اختبر نفسك" action, chapter-level and custom-quiz entry points, quiz-performance panel, and quiz/challenge views from the active renderer. Unknown legacy view states now safely fall back to the home screen.
- **API changes:** Removed student quiz, review, quiz-result, daily-challenge, and challenge-result endpoints from the Mini App POST route table. Existing quiz code and database records are preserved; no student history or question-bank rows were deleted.
- **Not removed:** Exam-date calendar/reminders, study plans, flashcards, focus sessions, books, materials, and ordinary AI chat. These are separate study tools, not interactive quizzes.
- **CI repair:** The CI workflow already had other test suites, but the dedicated `tests/test_auth.py` suite was missing. Added isolated authentication unit tests for Telegram Mini App HMAC validation; the tests load only the pure validator AST node and do not import/start the Telegram bot or require secrets.
- **Files changed:** `index.html`, `bot (11).py`, `README.md`, `tests/test_auth.py`, `WORK_LOG.md`.
- **Validation status:** GitHub Actions CI run #68 passed all steps: Python compilation, all discovered unit tests, JavaScript syntax checks for `world.js` and extracted inline PWA code, and JSON asset validation. Device/live-server validation remains pending.
- **Deployment status:** PR #11 merged into `main` as commit `afe25d358f4759b9c7bcef8dbe9e1551d30d99da`. The running bot has not yet been confirmed updated.

## 2026-11-28 — Show grounded answer sources by default

- **AI quality finding:** The retrieval pipeline already filters relevant book excerpts and narrows final references to cited/high-coverage excerpts, but `show_src` defaulted to off. As a result, students could receive book-grounded answers without seeing the book/page line beneath the answer.
- **Changes made:** Made source labels visible by default only when qualifying source hits exist. Preserved explicit historical empty-string `off` settings and the current `/ai sources off` owner control; unset settings now default to on.
- **Tests added:** Added pure unit tests for unset/on/legacy-off/explicit-off/unavailable source-visibility settings without importing or starting the bot.
- **Files changed:** `bot (11).py`, `README.md`, `tests/test_source_visibility.py`, `WORK_LOG.md`.
- **Validation status:** GitHub Actions CI run #71 passed all steps: Python compilation, all unit tests (including source-visibility tests), JavaScript syntax checks, and JSON asset validation. Live answer and Android UI testing remain pending.
- **Deployment status:** PR #12 merged into `main` as commit `b3b3c61b89bdd4e02828c9fdceb9f85e6a38618b`. The running bot has not yet been confirmed updated.

## 2026-11-28 — Improve textbook retrieval when SQLite FTS is unavailable

- **AI quality finding:** The non-FTS fallback searched with OR-LIKE predicates but applied `LIMIT 400` without ranking. In a large source library, early generic matches could fill the limit and exclude a later passage matching more of the student's question.
- **Code change:** Rank fallback candidates by the number of query tokens matched before applying the 400-row cap. Existing subject/source/content-type filters and final coverage sorting remain unchanged.
- **Regression tests:** Added an in-memory SQLite test with 400 generic matches followed by a stronger match, plus a subject-filter test. Tests execute the actual `search_chunks` function extracted from the bot source without importing or starting the bot.
- **Files changed:** `bot (11).py`, `tests/test_search_fallback.py`, `WORK_LOG.md`.
- **Validation status:** GitHub Actions CI run #76 passed all steps: Python compilation, all 33 unit tests, JavaScript syntax checks, extracted PWA JavaScript syntax, and JSON asset validation. The first run caught a missing subject mapping in the test fixture; it was fixed without changing production subject filtering. Live database/provider performance testing remains pending.
- **Deployment status:** PR #13 merged into `main` as commit `507c3b713159e4701ff4eb460614ae74138c9c98`. The running bot has not yet been confirmed updated.

## 2026-11-28 — Make fallback-search ties deterministic

- **Review correction:** Re-read current `main` after PR #14 was opened. Current main already contains relevance ranking in the non-FTS fallback path; PR #14 was redundant and was closed rather than merging duplicate logic.
- **Change:** Kept the existing relevance ranking and added `c.rowid DESC` as an explicit deterministic tie-breaker when two fallback chunks match the same number of query terms.
- **Tests:** Added isolated SQLite tests for relevance order, stable rowid tie-breaking, and ensuring query text is not interpolated into SQL.
- **Files changed:** `bot (11).py`, `tests/test_search_fallback.py`, `WORK_LOG.md`.
- **Validation status:** GitHub Actions CI run #80 passed all steps, including Python tests, JavaScript checks, PWA inline script validation, and JSON assets.
- **Deployment status:** PR #15 merged into `main` as commit `39d9b59696d772fec8c63bc572d047691c18f813`.

## 2026-11-28 — Improve Iraqi-dialect subject and question routing

- **Finding:** The lightweight question router already understood several Iraqi forms (for example `شنو`, `شلون`, and `ليش`), but missed common student wording such as `كيميا`, `فيزيا`, `شكد يساوي`, `احسبلي`, `شنو معنى`, `انطيني مثال`, and `شلون يصير`.
- **Change:** Added these narrowly scoped aliases to subject detection and question-type patterns for problem, definition, example, explanation, and comparison questions. Existing standard Arabic patterns remain intact; no model/provider call is added.
- **Tests:** Added isolated tests loading only pure helper functions from the bot source, covering Iraqi phrases and standard Arabic regression cases.
- **Files changed:** `bot (11).py`, `tests/test_iraqi_dialect.py`, `WORK_LOG.md`.
- **Validation status:** GitHub Actions CI run #76 passed all steps, including the Iraqi dialect routing tests.
- **Deployment status:** PR #13 merged into `main` as commit `507c3b713159e4701ff4eb460614ae74138c9c98`.

## 2026-11-28 — Isolate unrelated new questions from previous topic context

- **User clarification:** A new question unrelated to the previous one must not be connected to the previous topic.
- **Finding:** `_ask_one` passed the last four chat turns to every ordinary study question, even when the intent classifier correctly marked it as a new `study` question. This could encourage the model to carry an unrelated previous topic into the new answer.
- **Change:** Only explicit `follow` messages now receive prior conversation turns (up to `MAX_HISTORY`). Independent study questions receive an empty conversational history; their answer is grounded in the current question and retrieved textbook excerpts. Existing chat handling remains separate.
- **Tests:** Added source-level regression tests to ensure only follow-ups load teacher conversation history, while generic/nocache behavior remains unchanged.
- **Files changed:** `bot (11).py`, `tests/test_context_isolation.py`, `WORK_LOG.md`.
- **Validation status:** The first CI run caught a malformed escaped newline that commented out the history assignment; fixed it as a separate commit. GitHub Actions CI run #89 then passed all steps.
- **Deployment status:** PR #18 merged into `main` as commit `614bd7b05edcba327169782e9e2bb8615a02ee58`.

## 2026-11-28 — Improve Iraqi Arabic follow-up understanding (rebased)

- **Change:** Reapplied the expanded Iraqi short-follow-up vocabulary on top of current `main`, including fillers for "النقطة", "الجزئية", "الخطوة", "مثال ثاني", and "مثال ابسط".
- **Guard:** Only short utterances made entirely of approved follow-up phrases/fillers route to previous context. Longer academic questions and greetings remain separate.
- **Tests:** Added isolated classifier tests covering common Iraqi follow-ups, new study questions, greetings, and comparisons.
- **Files changed:** `bot (11).py`, `tests/test_followup_intent.py`, `WORK_LOG.md`.
- **Validation status:** The first CI run caught prefix-order ambiguity (`كمل شرحك` matched `كمل` first). Updated the pattern to try longer phrases before prefixes. GitHub Actions CI run #93 passed all steps.
- **Deployment status:** PR #19 merged into `main` as commit `612525bb170ef90a08981e1b022e3299d3c6830b`.


## 2026-11-28 — Make conversations the primary app navigation

- **User-requested direction:** Replace the subject-first app experience with one general conversation space, with a chat-history drawer similar to ChatGPT. Keep unrelated questions independent; only explicit follow-ups should continue the prior topic.
- **UI changes:** Replaced the bottom-navigation "المواد" tab with a direct "محادثة" tab that starts a fresh conversation. The home screen now foregrounds "محادثاتك" with actions to start a new chat or open the chat drawer, instead of the subject carousel and resume-by-subject card.
- **Legacy entry points:** Existing subject pages, quiz APIs, and stored learning data are preserved for now; this UI batch removes the subject-first navigation, not the underlying legacy code or data.
- **Files changed:** `index.html`, `WORK_LOG.md`.
- **Validation status:** Awaiting GitHub Actions CI for this branch. No live Android/device test has been performed.
- **Deployment status:** Not deployed; changes are on a feature branch pending CI and review.


## 2026-11-28 — Organize chat history by recency

- **Chat-history UX:** Grouped saved conversations into "اليوم", "آخر 7 أيام", and "سابقاً" using the existing `updated_at` field returned by the chat-list API.
- **Search UX:** Kept live title filtering and added a distinct no-results message when a search has no matches; the empty-history message remains for accounts with no conversations.
- **Safety/compatibility:** No database schema, API contract, message content, or conversation retention behavior changed. Invalid/missing timestamps fall into the older group.
- **Files changed:** `index.html`, `WORK_LOG.md`.
- **Validation status:** Awaiting GitHub Actions CI; no live device test performed.
- **Deployment status:** Not deployed; awaiting CI and review.


## 2026-11-28 — Add conversation renaming

- **User-facing change:** Added a rename control beside each saved conversation in the chat drawer. The rename sheet pre-fills the current title and limits it to 52 characters; successful saves refresh the drawer immediately.
- **Backend change:** Added an owner-scoped `chat_titles` metadata table and `/api/chat_rename` endpoint. Titles are stored separately from message rows, so renaming never edits or deletes the original conversation content. The API verifies that the conversation belongs to the authenticated user and exists in the Mini App history.
- **Compatibility:** Existing conversations continue to derive their title from the first user message until the user renames them. Deleting a conversation also removes its custom title. The database table is created through the existing startup migration path.
- **Regression tests:** Added isolated tests for title trimming, whitespace normalization, empty/non-string values, and the 52-character boundary.
- **Files changed:** `index.html`, `bot (11).py`, `tests/test_chat_rename.py`, `WORK_LOG.md`.
- **Validation status:** Awaiting GitHub Actions CI. No live Android/device or production database test performed.
- **Deployment status:** Not deployed; changes are on a feature branch pending CI and review.


## 2026-11-28 — Fix newly sent conversations missing from the drawer

- **Bug:** A first message could be successfully saved while the chat drawer was closed. The send handler refreshed the in-memory list, but the drawer was only redrawn when it was already open. Opening the drawer later rendered the stale in-memory list, which could still be empty.
- **Fix:** Opening the drawer now fetches the latest saved chat list and redraws it through the existing `refreshChats()` path. This covers normal text and image/OCR sends after the server has accepted the request, without changing message persistence or chat IDs.
- **Files changed:** `index.html`, `WORK_LOG.md`.
- **Validation status:** Awaiting GitHub Actions CI; no live Android/device test performed.
- **Deployment status:** Not deployed.


## 2026-11-28 — Pin important conversations

- **User-facing change:** Added a star control to each conversation in the drawer. Pinned conversations appear in a dedicated "مثبّتة" group above the recency groups, regardless of their last activity. The same control unpins them.
- **Backend change:** Added an owner-scoped `chat_pins` table and `/api/chat_pin` endpoint. The endpoint validates the boolean state and verifies the conversation belongs to the authenticated Mini App user before inserting or removing the pin.
- **Compatibility:** The chat list returns a `pinned` flag and orders pinned items before recent items. Deleting a chat also deletes its pin metadata. Existing message content and history are untouched.
- **Regression tests:** Added endpoint tests for pinning, unpinning, invalid states, missing conversations, and user isolation using an in-memory SQLite database.
- **Files changed:** `bot (11).py`, `index.html`, `tests/test_chat_pins.py`, `WORK_LOG.md`.
- **Validation status:** Awaiting GitHub Actions CI; no live Android/device or production database test performed.
- **Deployment status:** Not deployed.


## 2026-11-28 — Fix chat history list HTTP method mismatch

- **Root cause:** The frontend called `/api/chats` without a request body, so the shared API helper sent HTTP GET. The backend registers `/api/chats` only in `ROUTES_POST`. Both startup history loading and drawer refresh therefore failed; the refresh helper swallowed the error and left the drawer empty even when messages had been saved.
- **Fix:** Both frontend calls now pass an empty object, making the shared API helper send POST as required by the backend route.
- **Regression coverage:** Added tests asserting both frontend call sites use POST and that the backend route remains registered as POST.
- **Files changed:** `index.html`, `tests/test_chat_list_method.py`, `WORK_LOG.md`.
- **Validation status:** Awaiting GitHub Actions CI. No live Telegram/Android device test performed.
- **Deployment status:** Not deployed.


## 2026-11-28 — Search inside conversation messages

- **User-facing change:** The chat drawer search now searches saved message text as well as conversation titles, including conversations outside the most recent 80 when they contain a matching message. Results update as the user types, with a short debounce and stale-response protection.
- **Backend change:** Extended the owner-scoped `/api/chats` query with a bounded search term. Matching is performed only against the authenticated user's Mini App messages and custom titles; SQL wildcard characters are escaped so user input is treated literally.
- **Compatibility:** Empty search retains the existing newest-80/pinned-first behavior. Existing chat titles, pins, messages, and history APIs are unchanged.
- **Regression coverage:** Added focused tests for query normalization/wildcard escaping and the backend/frontend search wiring.
- **Validation status:** Awaiting GitHub Actions CI. No live Android/device or production database test performed.
- **Deployment status:** Not deployed; changes are on a feature branch pending CI and review.


## 2026-11-28 — Comprehensive conversation experience improvements

- **Conversation memory isolation:** Kept history scoped to the account, exact conversation ID, and message source (Mini App vs Telegram). Only explicit follow-up intent receives study context; unrelated new questions still start without previous-topic history. Added an index on owner/conversation/message ID for faster history reads.
- **Long conversation loading:** The history API now returns the most recent 120 messages in chronological order and includes stable message IDs, instead of returning only the oldest 120 messages.
- **Edit latest question:** Added an owner-scoped endpoint to revise the latest text question and regenerate its answer. The update is committed only after a fresh answer is generated; provider failures leave the saved conversation unchanged. Older questions and image prompts are rejected rather than silently rewriting prior context.
- **Regenerate answer:** Added an endpoint to regenerate the most recent answer without using the answer cache. It keeps the original prompt and only replaces the assistant response after successful generation.
- **Copy answer and UI controls:** Added per-answer copy controls, latest-question editing, regeneration controls, an edit-mode banner, and retained quick follow-up chips. The client refreshes server history after edits/regeneration so message IDs stay in sync.
- **Search:** Drawer search now matches saved message bodies as well as custom titles, with bounded query length, literal LIKE wildcard escaping, debounce, and stale-response protection.
- **Regression tests:** Added independent tests for message search, per-conversation/source memory isolation, latest-history window ordering, edit/regenerate ownership and mutation safety, and frontend route/control wiring. Updated the earlier chat-list method regression to account for the new search payload.
- **Validation status:** GitHub Actions CI is being rerun after the previously failing stale assertion was corrected. Android/Telegram live-device testing and live model-provider regeneration remain unverified.
- **Deployment status:** Changes are on the feature branch in PR #28; not merged or deployed.


## 2026-11-28 — Fix missing new conversations and make chat search failures visible

- **Root cause addressed:** Mini App chat prompts were previously persisted only after the model completed. If generation timed out or failed, there was no message row, so the new conversation was absent from the list and there was nothing for search to find.
- **Durable first write:** `api_chat` now stores the user's prompt before calling the model, calls the model with `save=False` to avoid duplicate writes, and inserts the assistant answer only after successful generation.
- **Correct follow-up context:** `db_save_message` now returns the inserted message ID. The model receives this as `history_before_id`, so the just-saved prompt is excluded from prior history and cannot be mistaken for the previous turn.
- **Image flow:** OCR prompts are persisted before image reading/model work. OCR or model failures no longer erase the user's conversation entry.
- **Client recovery:** Failed sends trigger a history refresh and chat-list refresh so saved prompts become visible immediately. Chat-list/search failures are no longer silently swallowed; the drawer shows the error and a retry action.
- **Search input continuity:** The drawer restores its visible input value from the active search state, preventing an invisible stale filter after reopening the drawer.
- **Regression tests:** Added SQLite-backed tests proving a prompt is written before the model call, remains searchable when model generation fails, IDs are returned for history cutoffs, image prompts persist before OCR, and the UI refreshes history/list on send errors.
- **Validation status:** Awaiting GitHub Actions CI. Live Android/production-provider verification remains unavailable from the repository connector.
- **Deployment status:** Changes are isolated on a fix branch pending CI; not merged or deployed.


## 2026-11-28 — Compatibility follow-up for chat persistence hotfix

- The core save-first persistence and visible chat-list error recovery landed on main in PR #30 and passed CI #130.
- Added a backward-compatible GET mapping for `/api/chats` alongside POST. GET requests can pass the search term in the query string; current clients continue using POST with JSON.
- Set the self-updater's default repository to `lkg75589-cyber/ustaz-bot` when `GITHUB_REPO` is unset or blank; an explicit repository setting still takes precedence.
- Added a focused test for GET/POST route registration, visible retry action, and blank-setting updater fallback.
- Validation status: Awaiting CI for the compatibility-only follow-up. The running production host and Android app remain outside the available test environment.


## 2026-11-29 — Guest lecture access without login

- **Problem:** When the PWA opened outside Telegram with no valid local session, startup stopped at the Telegram login screen before students could reach the YouTube lecture library.
- **Guest viewing:** Unauthenticated visitors now land on a focused lecture library, can search the public teacher/video catalogue, and can play embedded YouTube lectures immediately without creating an account or entering a login flow.
- **Account boundary:** Guest mode exposes only public lecture discovery and playback. Personal chat history, profile, saved progress, subscriptions, and other account features remain behind Telegram authentication.
- **Public API boundary:** Added a dedicated public lecture-discovery endpoint that uses a non-user guest identity and forces the public all catalogue. It does not call the normal authenticated API dispatcher or return personal user records.
- **Abuse protection:** The public endpoint is rate-limited per IP (12 requests/minute) and globally (60 requests/minute) to reduce YouTube API quota abuse. Request sizes remain bounded by the existing API body limit.
- **Session recovery:** An expired standalone PWA session falls back to guest lecture access rather than blocking video viewing behind another login screen. Telegram WebApp authentication behavior remains unchanged.
- **Regression coverage:** Added tests for the unauthenticated guest boot, direct player, public-only search route, auth bypass placement, and rate limits.
- **Validation status:** Pending GitHub Actions CI. No live Android/PWA device test has been performed in this change batch.
- **Deployment status:** Isolated on feat/guest-lecture-access; not merged or deployed yet.


## 2026-11-29 — Image question speed and failure handling

- **Root cause:** Image OCR could wait on Gemini model fallbacks (including repeated requests after 404/429), then Mistral, then two OCR.space engines with long timeouts. After OCR, image text was passed through the multi-question splitter, which could trigger up to six sequential model calls.
- **Bounded vision path:** Added configurable shared image-read and image-answer budgets. Gemini vision now uses a separately configurable model, uses only the configured vision model (no slow model-discovery sweep), and does not probe alternate models after rate limiting. If it fails, the existing Mistral and OCR fallbacks are tried within the shared deadline. Mistral and OCR.space honor the same image-read deadline; provider concurrency waits fail sooner for image requests.
- **Single-pass solving:** Image-extracted text is no longer split into up to six serial model requests. The entire readable exercise is sent in one structured solve request, while ordinary typed multi-question messages retain their existing splitting behavior.
- **Clearer errors:** Telegram photo handling tracks whether failure happened during download, reading, or solving. Students are told separately when the image was read but the answer providers failed. The Mini App OCR route now returns a clear busy/provider-failure response after successful image reading.
- **Owner diagnostics:** /ai status now reports the number of configured image-reading providers and the image-read deadline.
- **Regression coverage:** Added tests for single-pass image solving, unchanged typed multi-question splitting, shared OCR fallback deadline, missing vision-provider configuration, stage-specific photo messages, and configured time budgets.
- **Validation status:** Pending GitHub Actions CI. Actual provider-key health and live Telegram image tests require the running host and its private environment variables; those are not accessible through the repository.
- **Deployment status:** Isolated on fix/photo-question-speed-errors; not merged or deployed yet.

## 2026-11-29 — Expand owner-only HTML update reports and record the audit trail

- **Owner request:** Make the HTML update report substantially more detailed, and keep a durable record of the development work.
- **Report changes:** Expanded the owner-only HTML report with a per-file before/after size and SHA-256 table; latest Git commit metadata; update trigger, timestamp, repository/branch, runtime filename, Python version, and memory snapshot; a categorized change summary; recorded updater validation results; direct GitHub Actions links; and explicit limitations explaining that server-side file checks do not prove live feature behavior. Secrets, API keys, tokens, and student data remain excluded. Delivery remains restricted to configured owner IDs.
- **CI finding 1:** The first PR run failed because the isolated report unit test did not provide the `requests` module used only to URL-encode a branch name. **Fix:** Removed that unnecessary dependency from URL construction.
- **CI finding 2:** The second run failed because the isolated test namespace did not provide the `platform` module. **Fix:** Read the Python version from the standard `os.sys` runtime object instead.
- **CI finding 3:** The third run failed because the isolated test namespace does not define `__file__`. **Fix in this commit:** Resolve the runtime filename from `__file__` when available, with the known application path under `APP_DIR` as a safe fallback.
- **Files changed:** `bot.py`, `WORK_LOG.md`.
- **Validation status:** Earlier CI runs reached the full unit-test suite (114 tests); the report test exposed the isolated-namespace compatibility issues above. The latest run failed only at report construction before the remaining validation steps. CI must pass on the current commit before merge.
- **Deployment status:** PR #43 remains open and is not deployed. Do not run the production `/update` command until CI passes and the change is merged. A live Telegram delivery of the revised HTML report is still pending.
- **Next steps:** Re-run/inspect CI on this commit; merge PR #43 only after all checks pass; then request one production `/update` and verify that the owner receives the detailed HTML report.

## 2026-11-29 — Merge detailed HTML update report after successful CI

- **Pull request:** PR #43 (`Expand HTML update report with full audit details`) was squash-merged into `main` as commit `7b22057eec785d0d326ac1e15efc6a0d6f733447`.
- **Final CI result:** Run #183 (`46235905945`) passed. Python compilation, all 114 discovered unit tests, JavaScript syntax validation, extracted PWA JavaScript validation, and JSON asset validation completed successfully.
- **Post-merge repository check:** Confirmed that `main/bot.py` contains the detailed HTML report implementation and that `main/WORK_LOG.md` contains the development history for this change.
- **Deployment status:** Merged to GitHub `main`, but the running Wispbyte instance has not yet been updated or verified. The revised HTML report has not yet been confirmed delivered to Telegram.
- **Next step:** The owner must send `/update` to the running bot. After the host downloads the merged files and restarts, verify the update result and confirm receipt of the expanded owner-only HTML report.

## 2026-11-29 — Rebuild image reading around isolated, real vision fallbacks

- **Owner issue:** Image questions were still failing after repeated OCR changes. The latest visible provider error was Mistral OCR HTTP 402 (the endpoint requires a paid entitlement), while Gemini and Mistral Vision had not been producing a usable answer.
- **Root causes found in the code:** Gemini Vision shared the exact `gem{key}` circuit breakers with ordinary text generation, so text-provider rate limits/permission failures could suppress image attempts too. The image pipeline had no OpenRouter vision route despite configured OpenRouter keys; it only used Mistral OCR (paid) and OCR.space after the two vision services.
- **Changes made:** Give Gemini Vision its own `gemv:{key}` circuit breakers and round-robin key selection. Expand the current supported Gemini model fallback list. Add Mistral Vision model fallback and key rotation. Add a real OpenRouter image-input fallback using a separate explicit list of image-capable models and independent circuit breakers. Increase default read budget to 45 seconds and reserve bounded windows for each provider. Keep a single global deadline so the chain cannot loop indefinitely.
- **Paid OCR protection:** Disable Mistral OCR by default because the connected Mistral account returned HTTP 402. It can only be re-enabled explicitly with `MISTRAL_OCR_ENABLED=1`; an ordinary image attempt will no longer waste time on an endpoint the account cannot use. OCR.space remains optional when `OCR_API_KEY` is configured.
- **Diagnostics:** Expand retained provider-attempt history so `/ai status` can show Gemini, Mistral Vision, and OpenRouter failure details instead of only the final provider's 402.
- **Configuration docs:** Updated `.env.example` with the OpenRouter vision model list, OCR opt-in switch, and revised image time budgets.
- **Regression tests:** Add tests for Gemini/text breaker isolation, OpenRouter image-model fallback, reserved time for all vision providers, no default calls to paid Mistral OCR, and complete per-provider failure diagnostics.
- **Validation status:** Pending GitHub Actions. No production API key was read or exposed; live provider authentication must be verified with the owner's configured environment after deployment.
- **Deployment status:** Isolated on `fix/reliable-image-reading-pipeline`; not merged or deployed.
- **Next steps:** Pass CI, merge the fix, update Wispbyte once, then test one real Telegram image and inspect `/ai status`. If all providers reject the configured keys, the status output will now identify the precise provider/model error rather than reporting a generic OCR failure.

## 2026-11-29 — Merge image-reading reliability fix after successful CI

- **Pull request:** PR #44 (`Make image reading reliable with isolated vision fallbacks`) was squash-merged into `main` as `8b007c90b5134506b293347110c1727cbb680920`.
- **Final CI:** Run #185 (`46236933085`) passed. Python compilation, the complete discovered unit-test suite, JavaScript syntax, extracted PWA JavaScript, and JSON asset validation all succeeded.
- **Post-merge verification:** Confirmed `main/bot.py` contains the isolated Gemini Vision breaker, the OpenRouter image route, free-first vision model defaults, explicit Mistral OCR opt-in, and the new image deadline configuration. Confirmed `.env.example` documents the same defaults.
- **Important runtime boundary:** GitHub CI does not have access to Wispbyte's private API environment. The code is merged but the running bot is not verified until the owner triggers `/update`, submits a real image, and checks `/ai status`.
- **Next verification:** After deployment, one real photo should be sent. A successful read confirms the live provider path; if it fails, `/ai status` will expose the exact Gemini Vision, Mistral Vision, and OpenRouter Vision provider errors for the next targeted correction.

## 2026-11-29 — Fix empty OpenRouter Vision replies and increase image fallback resilience

- **Owner-reported production failure:** Gemini Vision timed out after 12 seconds; Mistral Vision reported all keys temporarily circuit-open or timed out; OpenRouter's `nvidia/nemotron-3.5-super-vl:free` returned an empty message.
- **Root cause addressed:** Nemotron 3.5 Super VL has reasoning enabled by default. For OCR-style extraction, reasoning could consume the output budget without returning the requested text. The vision request now explicitly disables reasoning for Nemotron.
- **Fallback coverage:** Replaced the generic `openrouter/free` auto-router fallback with explicit free vision models: Google Gemma 4 26B A4B and InclusionAI Ling 3.2 Flash, after Nemotron. Increased OpenRouter output tokens and request timeout.
- **Timeout resilience:** Increased default shared image-read budget to 55 seconds and provider windows to Gemini 20s, Mistral Vision 14s, and OpenRouter 18s. Gemini Vision now continues to alternate models on the same key after a timeout rather than abandoning that key's model fallbacks.
- **Regression tests:** Updated the budget expectations and provider-window deadline assertions.
- **Pull request:** PR #45 was squash-merged into `main` as `89f427bf5b5430f766a6b0d3dc55282a8908856d`.
- **CI:** Run #192 (`46238091773`) passed Python compilation, all 116 discovered unit tests, JavaScript syntax validation, extracted PWA JavaScript validation, and JSON asset validation.
- **Deployment boundary:** The code is merged to GitHub `main`, but no live Wispbyte API credentials or production image were available to verify the providers. The owner must send `/update`, then test an image and inspect `/ai status`. Do not describe image reading as fixed until a real production image succeeds.



## 2026-11-29 — Integrate Mini App image failure diagnostics with the latest vision fix

- **App path confirmed:** The Mini App `/api/ocr` handler calls the same `read_image()` pipeline as Telegram. The reported timeout/empty reply therefore affects the app's image question flow as well.
- **Integrated latest main changes:** Preserved the already-merged Nemotron reasoning-disable setting and the 55-second shared image deadline. Rebased the targeted work on top of the latest main rather than overwriting the concurrent vision fix.
- **Gemini timeout/key rotation:** Limit each individual Vision request to 6 seconds so a stalled key does not consume the whole 20-second Gemini window; move to the next configured key on timeout. HTTP model errors still permit model fallback.
- **OpenRouter vision fallback:** Add free image-capable Gemma 4 31B, Gemma 4 26B A4B, and Nemotron 3 Nano Omni fallbacks, followed by the feature-aware `openrouter/free` router. Keep reasoning disabled for Nemotron and retain its larger output allowance.
- **Empty-response diagnostics:** Record the actual served model, finish reason, refusal/reasoning-only/empty-choice hints when OpenRouter returns HTTP 200 without text, then continue to the next model.
- **Bounded requests and breakers:** Use separate connect/read timeouts for Mistral Vision and OpenRouter. When all model/key combinations are temporarily blocked, report the nearest breaker cooldown rather than a generic timeout.
- **Configuration and regression tests:** Align `.env.example` with the code defaults; add a regression scenario for Nemotron returning empty content, a missing model, and a later successful model. Assert that Nemotron reasoning is disabled and provider requests have bounded timeouts.
- **Validation status:** Pending CI on this rebased branch. No Wispbyte secrets or settings were changed. Production behavior remains unverified until the owner updates the host and tests a new Mini App image.

- **CI trigger branch:** This exact integrated source is mirrored on the CI-enabled branch so the repository workflow validates the same code proposed for merge.


- **Final CI result:** PR #49 (commit `7aec1fa4ec10910caa2f104ac7d7fe0bf7f40af5`) passed GitHub Actions run #195 (`46238483218`): Python compilation, all 116 discovered tests, JavaScript syntax, extracted PWA JavaScript, and JSON validation.
- **Merge:** Squash-merged to `main` as `fec965d20e7ca927df4fd44c46f216afdf3165e3`.
- **Production status:** GitHub main is updated; Wispbyte has not yet been verified. Owner must run `/update`, then test a new image in the Mini App. Do not claim live image reading is fixed until that test succeeds.


## 2026-11-29 — Curriculum alignment scope: Iraqi sixth scientific, 2026–2027

- **Owner decision:** The first curriculum-alignment release targets sixth scientific only, using the Iraqi curriculum for academic year 2026–2027. Sixth literary is explicitly deferred until the scientific track passes its acceptance tests.
- **Problem to solve:** Current answer generation can produce generally correct explanations that diverge from the textbook's terminology, sequence, laws, or worked-solution method. The current default answer mode is flexible, and retrieved book passages are described to the model as optional supporting material; this is not sufficient for a curriculum-faithful tutor.
- **Initial code audit:** `_ask_one()` retrieves from mixed `book`, `qa`, and `mulzama` sources; `_relevant_hits()` applies a token-coverage threshold; and the flexible answer mode explicitly permits answering from model knowledge when no passage is found. The system prompt asks for an easy Iraqi sixth-preparatory method but does not enforce a verified 2026–2027 official-book source.
- **Important data dependency:** Code changes alone cannot establish curriculum fidelity. The live SQLite source library must contain the correct 2026–2027 official sixth-scientific textbooks, with reliable subject, edition/year, chapter, and page metadata. The deployment database and its uploaded books are not accessible through the GitHub repository, so their coverage must be audited separately without exposing student data.
- **Implementation direction:** Build a curriculum-aware retrieval/answer path that prioritizes official ministry textbooks over notes and generic Q&A; identify source edition and subject; require relevant textbook evidence before claiming a solution is textbook-based; preserve a clear fallback when the exact method is not found; and add subject-by-subject regression fixtures based on verified textbook examples and ministerial model answers.
- **Acceptance gate:** Do not enable sixth literary or call the scientific track complete until representative questions from every sixth-scientific subject are checked against the 2026–2027 source books, including photographed questions, calculations, definitions, explanations, and ministerial-style answers.
- **Branch:** `feat/iraqi-sixth-scientific-2027-curriculum`.
- **Code status:** This commit records the agreed scope and audit findings only. No production answer behavior has been changed yet; implementation and tests are the next work item.
- **Deployment status:** Not merged or deployed.


## 2026-11-29 — Enforce textbook-only sources for study answers

- **Owner clarification:** Prioritize the school textbook only. Do not use study notes, worksheets, saved Q&A, or ministerial-question collections in ordinary explanations and solutions. Ministerial materials may be considered later in a separate difficult-question practice mode, after textbook coverage is established.
- **Retrieval change:** Added a dedicated study-answer retrieval function that requests source kind `book` only. It also restricts results to the seven sixth-scientific subjects and removes cross-subject matches from the legacy search's low-result expansion. Existing `qa`, `mulzama`, literary-subject, and general-source records are excluded from explanations and solutions; the general mixed-source search remains available to unrelated legacy code paths.
- **Book-title screening:** Reject obvious teacher guides, special-track books for the distinguished-student stream, annotated/indicator editions, and note/summary titles even if they were mistakenly imported with `kind='book'`. Keep the standard student English activity book eligible as a student curriculum companion. This is a defensive title filter, not a substitute for checking the actual uploaded file's cover/edition.
- **Grounding policy:** Added an always-appended curriculum policy for Iraqi sixth scientific, academic year 2026–2027. It requires the assistant to follow the textbook's terminology, definitions, laws, order, and worked-solution method, and prevents flexible-answer settings or owner prompt overrides from weakening the source restriction.
- **No-source behavior:** When a successful search finds no relevant textbook passage, the answer path returns a clear request for the chapter or textbook-page image instead of asking a model to guess from general knowledge. A separate temporary-error response distinguishes an unavailable/broken book index from a genuine no-match result.
- **Cache safety:** Added a curriculum profile version to system/cache/fixed-answer keys so exact old answers are not reused. Newly cached source references carry the curriculum profile, and similar-answer fallback rejects legacy entries without that profile as well as any non-book source.
- **Regression tests:** Added tests for book-only source selection, preservation of question-type filters, no-guess behavior when no book passage is found, and cache-profile invalidation.
- **Important verification limit:** The GitHub repository does not contain Wispbyte's live SQLite book library. This code change enforces `kind='book'`, but the actual titles, editions, completeness, and correctness of the 2026–2027 sixth-scientific textbook files still need a library audit. No claim is made yet that all seven subject books are present or verified.
- **Branch:** `feat/iraqi-sixth-scientific-2027-curriculum`.
- **Deployment:** Not merged or deployed. Awaiting CI and code review.


## 2026-11-29 — Make the owner book inventory useful for curriculum verification

- **Finding:** Public 2027 catalogues list standard sixth-scientific student books separately from English activity books, teacher guides, distinguished-student editions, and other supplementary files. A generic `kind='book'` tag alone cannot prove a file is the standard student textbook.
- **Retrieval guard:** Added conservative title screening so obvious teacher guides, distinguished-student editions, annotated/indicator copies, and note titles are not used as ordinary student-answer sources. The standard English activity book remains eligible as a student curriculum companion.
- **Owner diagnostics:** Changed `/books` to list only records tagged as books (not saved Q&A). It shows each title, subject, page/chunk counts, stored year when present, and whether the title is eligible, missing edition proof, or automatically excluded. The report explicitly says eligibility is not proof that the uploaded file's cover/edition has been verified.
- **Verification requirement:** After deployment of this branch is eventually approved, inspect the actual `/books` output from Wispbyte and match each candidate against the correct 2026–2027 student-book cover and edition. Do not deploy the current PR before final CI and this inventory review.

- **Strict-edition rule:** Since the release target is the 2026–2027 school year, unlabelled books are not silently treated as current. The 2027 edition marker must be present in the metadata or title before retrieval accepts that source.
- **Subject certainty:** Study retrieval now requires a known sixth-scientific subject, either from the current chat routing or confidently inferred from the question. It no longer searches across all science subjects when the subject is ambiguous.


- **Final code validation:** GitHub Actions CI run #221 (46246525686) passed on the implementation/test commit a201fe753734005345fb50d948ef6b45a9b4d912: Python compilation, all 128 discovered unit tests, JavaScript syntax, extracted PWA JavaScript, and JSON validation succeeded. The subsequent branch-head change only records this result in this log; no answer-path code or tests changed after the passing run.
- **Current PR state:** PR #50 was subsequently merged into `main`. Production Wispbyte and its SQLite source library have not yet been populated by this downloader.


## 2026-11-29 — Curated sixth-scientific 2026–2027 textbook downloader

- **Owner request:** The owner clarified that he has not uploaded the books and asked that the assistant source and add the full textbook set, rather than asking him to upload each book manually.
- **Source research:** Located public secondary-mirror entries labelled as Iraqi Ministry student textbooks, edition 2026–2027, and recorded the associated Google Drive file IDs and expected page counts in `SIXTH_2027_BOOKS`. The manifest currently contains nine directly downloadable entries: mathematics (240), physics (284), chemistry (288), biology (228), Islamic education (164), English student book (143), Arabic part 1 (164), Arabic part 2 (112), and French (80). French was added as a supported separate subject so its content is not mixed with English.
- **Source qualification:** These file links are from an educational mirror that labels them as Ministry textbooks, not direct links from the Ministry portal. This provenance is stated in the bot's sync report. No claim is made that the mirror itself is the Ministry.
- **Books still pending:** English activity book (195 pages), English literature book (29 pages), and English literature activity book (24 pages) are listed in `SIXTH_2027_BOOKS_PENDING`. Their public catalogue entries identify them as 2026–2027 student materials, but the links located so far lead through a Telegram bot or do not expose a directly verifiable PDF. They are intentionally not downloaded from guessed URLs.
- **Runtime import:** Added owner-only `/syncbooks` dry-run and `/syncbooks import` commands. The importer uses a Google Drive allowlist, streams each file to a temporary disk path (rather than loading large PDFs into RAM), supports Drive's large-file confirmation page, validates PDF magic/size/page count and available cover text, then indexes one book at a time via the existing ingestion path.
- **Failure safety:** A failed download or pre-import PDF validation leaves the source library unchanged. If text extraction/OCR produces substantially fewer pages than expected, the newly created partial source is deleted. Existing same-title sources with conflicting edition/page metadata are not silently replaced.
- **Regression tests:** Added `tests/test_official_book_sync.py` for manifest completeness, unique IDs, pending-file disclosure, French subject coverage, host allowlisting, and PDF page/subject validation. Removed obsolete parser tests from the former ministry-index scraper after replacing that scraper with an explicit reviewed manifest.
- **CI:** GitHub Actions run #232 (`46249144550`) passed 136 discovered tests, Python compilation, JavaScript syntax, PWA JavaScript extraction, and JSON validation on commit `403d2fc0f36d4426cd678f67774c9cc04c1ef134`. The subsequent change to this log contains no runtime-code or test changes.
- **Production state:** No PDFs have yet been downloaded into Wispbyte's SQLite library. The downloader exists on this feature branch and is not deployed; actual Drive access, page counts, extraction quality, and import results must be confirmed by the running bot after the feature is merged and updated.


## 2026-11-29 — Textbook-only question generation and answer audit

- **Problem found:** The existing automatic question-bank worker used `random_chunks` defaults, which could select textbook, Q&A, or summary/mulzama sources. That was incompatible with the new student-book-only answer policy.
- **Strict source selection:** Question generation now requests `kind='book'` chunks only, requires a supported sixth-scientific subject, and validates the source using the same student-book and 2027 edition gate as textbook answers. Student quiz delivery and the question-bank counts also filter out non-book, out-of-year, and teacher/summary sources.
- **Language support:** The chunk-quality filter now accepts Latin-script passages for English and French books. Their generated questions and explanations remain Arabic, while source-language vocabulary/options and verbatim source quotations are preserved where useful.
- **Question volume:** The default generation target is 100 verified questions per eligible subject. Each item must quote a matching passage, pass structural/content filters, and be independently answered by a second model before it is promoted.
- **Automatic start:** After `/syncbooks import` finishes, the worker is enabled only if at least one valid sixth-scientific 2027 student book has actually been indexed. No automatic activation occurs when no eligible source exists.
- **Answer testing:** Added owner-only `/bookaudit [count] [subject]` (20 by default, capped at 40). It selects validated book questions, asks the normal teacher answer path without saving test chats, compares the returned choice with the stored verified answer, and reports whether retrieval reached the same subject's student book and the exact source book.
- **Regression tests:** Added `tests/test_textbook_question_bank.py` for Arabic and Latin chunk acceptance, language-aware question prompts, book-only generator selection, source filtering in student quiz delivery, and audit answer parsing.
- **Source verification caveat:** The current nine-file manifest is based on Google Drive links surfaced by the educational mirror pages, not files hosted directly by the Ministry. Three English supplementary books remain pending because catalogue links found so far route through Telegram rather than exposing a directly verifiable PDF. Public catalogues disagree on the mathematics book's page count (the linked mirror listing says 240 while another current catalogue snippet says 140); the importer keeps the exact page count associated with its linked Drive listing and rejects a file that does not match it.
- **Runtime/deployment state:** These question-bank changes are on a feature branch and are not deployed to Wispbyte. The nine manifest PDFs have not yet been downloaded into the production SQLite library; actual download, PDF checks, ingestion, and answer audit still require the merged build to run on Wispbyte. No successful runtime import is claimed.


- **CI result for question-bank PR #51:** GitHub Actions run #235 (46259643941) completed successfully on the PR head. It compiled Python, ran all 142 discovered unit tests (including the new textbook question-bank tests), checked JavaScript/PWA syntax, and validated JSON assets.
- **Merge:** PR #51 was merged into `main` on 2026-11-29. Merge commit: `4799ce1038b0c952a710b034a37b83cc94efb159`. Confirmed that `main` contains the book-only question generator, quiz filtering, and `/bookaudit` command.
- **Post-merge CI:** Main-branch run #236 was triggered by the merge and was still running at the time of this entry; its completion is recorded separately after verification.
- **Production remains unchanged:** This merge changes application code only. The source PDFs have not yet been imported into Wispbyte's SQLite library, and the post-import study/answer audit has not been run against the live service.

- **Verified post-merge CI:** Main-branch run #236 (46259817504), for merge commit `4799ce1038b0c952a710b034a37b83cc94efb159`, completed successfully. Run #237 (46259875895) also completed successfully.

## 2026-11-29 — Textbook-first answers with a general-knowledge fallback

- **Problem confirmed from the live code path:** `_ask_one()` returned immediately with a request for a textbook page whenever book retrieval returned no matching passage, or when the book index search raised an error. This prevented the language model from receiving perfectly readable questions, including questions extracted from images.
- **Answer-path change:** Removed that early return. Every understandable study question now continues to the configured answer-model chain even when the book search returns no passages or temporarily fails.
- **Source priority preserved:** Relevant sixth-scientific 2026–2027 textbook passages remain the controlling source. When a passage exists, the model must preserve the textbook's terminology, laws, sequence, and worked-solution method. Ordinary explanations still do not pull answers from handouts, ministerial-question collections, or saved Q&A as substitutes for the textbook.
- **Transparent fallback:** When no matching passage exists, the model is explicitly instructed to solve from reliable scientific/general knowledge, not to invent a textbook citation or page, and to disclose that the answer is not a verified quotation/solution from the indexed textbook. For recognized sixth-scientific subjects, the response also receives a clear source note.
- **Search outage handling:** A temporary textbook-index failure no longer blocks the answer-model attempt; it is recorded in logs and the model is instructed not to pretend that retrieval succeeded.
- **Cache safety:** Answers generated without textbook evidence are not written into the verified textbook answer cache. The curriculum/cache profile was bumped to invalidate results created under the previous refusal-only policy.
- **Prompt/help alignment:** Updated the base system instructions, flex/strict mode descriptions, curriculum policy, and `/ai mode` help text to reflect textbook-first answering with an honest fallback.
- **Regression tests:** Updated the textbook retrieval tests to verify both the no-match and search-error fallback instructions, ensure `_ask_one()` reaches the model call instead of short-circuiting, verify the new profile version, and prevent ungrounded fallback answers from entering the book-grounded cache.
- **Deployment/verification boundary:** Changes were committed directly to GitHub `main`. They have not been verified on the live Wispbyte process yet. The new build must be pulled/restarted and an actual image question should be tested. This change fixes the no-book refusal gate; it does not prove that every possible image is readable or every provider will always respond.

- **Final regression correction:** Updated the fallback wording assertion and aligned cache fixtures with the new curriculum profile.
- **Final CI:** GitHub Actions run #244 (ID `46267981834`) passed on commit `30bf322b467f4f09f2a2ee18bd853923605eab24`: Python compilation, all 144 unit tests, JavaScript syntax, extracted Mini App JavaScript, and JSON asset validation.
- **Live deployment remains unverified:** The change is on GitHub `main`; no authenticated connection to the Wispbyte production process or its SQLite library was available during this work. Run `/update` in the bot if the self-updater is active, then inspect `/ai status` and test a real image. Do not infer production success from CI alone.

## 2026-11-29 — Rich mathematical answers in Telegram

- **Root cause:** The Telegram response path explicitly told the model not to emit LaTeX, then converted any LaTeX delimiters into plain Unicode/text before sending. This destroyed the structure of fractions, roots, exponents, and grouped expressions; the PWA already had KaTeX rendering, so the visible defect was primarily in Telegram's text-message path.
- **Telegram rendering:** Added a Rich Message sender using the official Bot API `sendRichMessage` method and `<tg-math>` / `<tg-math-block>` tags. Inline and display LaTeX delimiters are converted to native rich math blocks while surrounding Markdown is retained.
- **Editing and replies:** Final answers can replace the temporary “working” message through `editMessageText` with `rich_message`. New multi-part answers use `reply_parameters` for the first part. Existing reply keyboards and source footers are preserved.
- **Compatibility:** If Telegram rejects Rich Messages or the endpoint is unavailable, the existing HTML/plain-text delivery path remains as a fallback. No Telegram SDK dependency was added; the Bot API is called through the existing `requests` dependency.
- **Prompt alignment:** Updated the Telegram answer-format instructions to request valid LaTeX in display/inline delimiters rather than forbidding LaTeX.
- **Regression coverage:** Added tests for display math, inline math, alternate delimiters, escaping of HTML-sensitive formula characters, reply preservation, and API rejection fallback.
- **CI:** GitHub Actions run `46269245467` passed on code commit `4fe8bbca34e9534fc6934d1415c4447fc95c8efd`; all 150 unit tests passed, plus Python compilation, JavaScript syntax, PWA inline JavaScript, and JSON validation.
- **Deployment boundary:** The changes are committed to GitHub `main`. They are not yet confirmed on the live Wispbyte process. After deployment, test the exact photographed expression and verify it renders as a fraction with the entire numerator/denominator inside the parentheses and exponent `-200` outside.

## 2026-11-29 — Preserve mathematical structure in photographed questions

- **Root cause:** The vision prompt previously requested a literal text transcription but did not require the model to preserve two-dimensional fraction layout, grouping parentheses, and exponent scope. A flattened OCR string could therefore turn a fraction raised to a power into a different mathematical expression. The PWA already renders LaTeX with KaTeX, and Telegram already has a Rich Message renderer; the work focused on the broken transcription-to-answer handoff rather than adding a duplicate rendering system.
- **Structure-aware transcription:** Replaced the generic photo OCR prompt with a math-aware transcription instruction that preserves numerator/denominator grouping, radicals, nested fractions, signs, brackets, complex-number symbols, and the exact scope of negative or positive exponents. The example explicitly distinguishes an exponent on the entire parenthesized fraction from an exponent on only one term.
- **Second-vision verification:** Added a bounded `IMAGE_MATH_VERIFY_BUDGET` (default 10 seconds, configurable from environment) and a second-pass verification for detected math images. When possible it chooses a different configured vision provider from the one that performed the initial transcription, compares the transcript against the original image, and returns a corrected transcript. If verification is unavailable or fails, the original transcript continues to the answer stage; verification failure alone never blocks the question.
- **Shared image path:** Routed both Telegram photo questions and Mini App image questions through the same `read_image_for_question()` function. Ordinary non-mathematical images keep the existing single-read path and do not incur the additional verification call.
- **Safer solving instructions:** Added a math-image answer policy requiring the model to restate the extracted expression in LaTeX before solving, preserve the original fraction/exponent scope, validate the final sign and result, and ask for a closer crop rather than inventing an unreadable symbol.
- **LaTeX normalization:** Added conservative repair for common math command names when the leading backslash is dropped (for example `frac` and `sqrt`), while deliberately not guessing missing fraction boundaries. Corrected normalization so display formulas retain `$$...$$` block delimiters and inline formulas retain `$...$` delimiters. The Telegram Rich Message renderer continues to use `tg-math-block` for display math and keeps its existing compatibility fallback.
- **Configuration and diagnostics:** Documented `IMAGE_MATH_VERIFY_BUDGET` in `.env.example` and exposed the configured verification time in `/ai status`.
- **Regression tests:** Added checks for image math detection, provider rotation during verification, graceful fallback when no verification provider exists, the shared Telegram/Mini App image route, display-vs-inline rendering, display bracket delimiters, and conservative LaTeX command repair. Updated persistence tests for the new shared image handler.
- **CI:** GitHub Actions run #? (ID `46271703179`) passed on commit `4111aca549ea56b0175dff6dc733e1a1c62a8dc3`: Python compilation, all 158 unit tests, JavaScript syntax, extracted Mini App JavaScript syntax, and JSON validation.
- **Deployment boundary:** The code and tests are on GitHub `main`. The live Wispbyte process, configured AI keys, and actual production image path were not accessible for an end-to-end runtime check. Deploy through the bot's `/update` command (or the hosting restart process), then send the same image and inspect `/ai status`. Do not treat passing CI as proof that the production model providers or deployment have already been updated.

## 2026-11-29 — Drop unsupported HTML widgets and prioritize clear math in Telegram

- **Owner direction:** Stop pursuing colored HTML widgets for now. Prioritize readable mathematical notation in Telegram; revisit richer visual styling only if Telegram enables the feature in production.
- **Correction:** Removed the sendWidget HTML path after the live Bot API returned INPUT_MEDIA_WIDGET_NOT_ALLOWED. Removed the owner /widgettest command and the widget-only test suite so the bot no longer attempts the unsupported method.
- **Answer delivery:** Restored a single math-first delivery path: sendRichMessage / editMessageText with rich_message and Telegram tg-math / tg-math-block. If Telegram rejects rich math, retain the existing Unicode/HTML fallback rather than blocking the answer. Removed the widget-specific 1500-character splitting.
- **Diagnostics:** Added owner-only /mathtest to send nested fractions, roots, a quadratic formula, and a grouped fraction with a negative exponent. It reports the actual Telegram API rejection reason if Rich Messages are unavailable.
- **Regression tests:** Expanded tests/test_rich_math_messages.py for nested fractions, quadratic formula structure, and inline math adjacent to Arabic prose.
- **Validation boundary:** Source changes are on main; live Wispbyte deployment and /mathtest have not yet been verified. Run CI, then /update and /mathtest on the production bot before claiming the math display is confirmed.
## 2026-11-29 — Stabilize phone-width math and verify textbook manifest links

- **Math-formatting review:** A second pass found the initial mobile-format instruction used inline `$...$` for `aligned` and only one backslash for line breaks. Corrected it to require display `$$...$$`, `\begin{aligned}`, alignment before `=`, and the proper LaTeX row-break `\\` between steps. Added the aligned example to the owner `/mathtest` command.
- **Regression coverage:** Added a test that evaluates the actual `FMT_TELEGRAM` prompt and checks display delimiters, the aligned environment, the `&=` alignment marker, and a doubled row-break. The existing renderer tests also cover nested fractions, roots, quadratic-formula notation, and multiline blocks.
- **Documentation:** Updated README with the Rich Math path, mobile-friendly aligned equations, and `/mathtest` instructions.
- **CI confirmation:** Main-branch run #294 (`46275567105`) passed all steps, including Python compilation, all 161 unit tests, JavaScript checks, extracted PWA JavaScript, and JSON validation. Additional prompt/test/documentation updates in this entry are queued for their own CI run.
- **Book-manifest audit:** Opened the eight public catalogue pages backing the nine-book manifest and followed their Google Drive links. The displayed titles, edition 2026–2027, subjects, and page counts agree with the manifest: mathematics 240, physics 284, chemistry 288, biology 228, Islamic education 164, English student book 143, Arabic parts 164 and 112, French 80. The linked Drive file IDs match the manifest entries. The source is an educational secondary mirror, not a Ministry-hosted repository; actual bytes, PDF covers, and extracted content still require runtime import validation.
- **Remaining English materials:** Found another catalogue listing for the English activity book (191 pages, 17.9MB, described as 2026–2027) but its page is inaccessible to automated download and no direct verifiable PDF link was exposed. Other listings describe it as 195 pages and route through a Telegram bot. The English literature and literature activity books are also still gated behind TeraBox/Telegram links. None were added to the automatic manifest without a directly verifiable file.
- **Production boundary:** The code can now download/import the nine Google Drive-listed books through `/syncbooks import`, but no Wispbyte database connection is available from GitHub. Therefore no book is claimed to have been imported or indexed in production; the owner must run `/syncbooks` to inspect the plan, then `/syncbooks import`, and review `/books` and `/bookaudit` output after deployment.
- **Final validation for this batch:** GitHub Actions run #299 (`46277165593`) passed on commit `1e9ae91560309b88eaa911052efdcb1c9b9ccc9a`: Python compilation, all 162 unit tests (including the real `FMT_TELEGRAM` prompt assertion), JavaScript/PWA checks, and JSON validation. The `/mathtest` sample now uses display-math delimiters for its nested fraction, quadratic formula, and aligned derivation.
- **Next live acceptance step:** After `/update` on the Wispbyte bot, run `/mathtest`. If it succeeds, inspect that the whole fraction, negative exponent, roots, and two-line `aligned` calculation are visible on the phone. Then run `/syncbooks` for the dry-run inventory, `/syncbooks import` for the nine direct Drive PDFs, `/books` for the actual imported inventory, and `/bookaudit 20` to audit answers against the indexed student books. GitHub CI does not download files into the live SQLite database.
## 2026-11-29 — Make textbook import resource-safe and resumable after Wispbyte was overloaded

- **Incident:** The owner reported that `/syncbooks import` drove CPU/RAM high enough for the Wispbyte bot to stop. No more large import was requested or launched from the GitHub side.
- **Root causes in the old import path:** whole-book parsing/indexing in one ingestion call, OCR attempts inside the same heavy pass for weak pages, and book-bank work not being isolated from import resource usage.
- **New bounded import path:** one book at a time; downloads streamed to a temporary file on disk (no full PDF held in Python memory); extracts four PDF pages per batch by default; runs at most one OCR worker per page at 100 DPI when a Vision/OCR key exists; invokes the memory governor before each page/OCR batch; cleans temporary objects and garbage-collects between batches.
- **Resume safety:** added persistent `book_sync_jobs` checkpoints (`source_id`, `next_page`, `status`, `last_error`, `updated_at`). Pages are checkpointed after each batch. A reconciliation pass removes only rows potentially written after the last saved checkpoint, preventing duplicate chunks after an abrupt restart. Partial sources stay `kind='book_sync'` and are invisible to normal student-book retrieval until completion.
- **Safe controls:** `/syncbooks status` reports per-book progress; `/syncbooks stop` requests a graceful stop after the current page batch; `/syncbooks import` resumes incomplete jobs and skips books already indexed with at least 80% page coverage. A non-blocking lock prevents concurrent imports.
- **Resource isolation:** pause the question-bank worker during imports if it was active; do not auto-start question generation or quizzes after importing. It remains paused for the owner to re-enable manually after the host is stable.
- **No OCR key behaviour:** image-only/weak pages no longer cause the whole import reader to crash solely because no Vision/OCR key is configured. The reader preserves extractable text, records the weak-page count, and still applies an 80% indexed-page acceptance threshold. Books below that threshold are removed from active use and marked retryable.
- **Regression coverage:** added/updated tests for streamed/batched sync structure, one-worker OCR, memory checkpoint callback, no-key weak page handling, resume checkpoint schema, partial source invisibility, 80% completed-book handling, and pausing the question-bank worker.
- **CI confirmation:** GitHub Actions run #313 (`46288811130`) passed on commit `dbf063a76d0a171158bd3c3bd817f7b1c839c072`; Python compilation passed, all 171 unittest cases passed, and JavaScript/PWA/JSON checks passed.
- **Production boundary:** only the GitHub repository has been updated and tested. The live Wispbyte SQLite database and resource graphs are not accessible through the available GitHub connection. Do not start import automatically on boot. After the updated code is deployed, the owner can inspect `/syncbooks status`; only then start or resume `/syncbooks import` if the host has memory headroom.
## 2026-11-29 — Prevent textbook sync from overwhelming constrained hosting

- **Root cause in the previous importer:** The earlier `/syncbooks import` downloaded and then passed each entire 143–288-page PDF through `ingest_bytes`, which held all extracted pages/chunks in memory and could trigger several OCR calls at once. A hosting restart could terminate the daemon thread and lose the current in-memory progress.
- **Resumable page-batch importer:** Replaced full-book in-memory ingestion with a sequential importer that reads two pages per batch by default (configurable `BOOK_SYNC_BATCH_PAGES`, bounded 1–8), writes each batch to SQLite, and stores the next page in `book_sync_jobs`. On restart/retry, it resumes from the last committed page and reconciles a batch if the process stopped between the DB insert and checkpoint update.
- **Visibility safety:** In-progress sources use kind `book_sync`, which is excluded from the normal book retrieval path. They are converted to `kind='book'` only after page coverage and text extraction checks pass, and only complete books become eligible for student answers.
- **OCR throttling:** Weak/image-only pages are OCRed individually at 100 DPI with one worker, rather than in concurrent groups of up to 12. The page OCR cache remains enabled. If no vision provider is configured, extractable text is kept and the sync does not fail solely because a few pages are images.
- **Hosting protection:** The importer is singleton-locked, pauses the question-bank generator during the import, checks memory before every batch and OCR page, supports owner `/syncbooks stop` and `/syncbooks status`, and records errors/progress in SQLite. A persistent high-memory condition stops at the last committed page instead of waiting indefinitely or starting parallel imports.
- **Memory-threshold correction:** The memory governor now detects the real cgroup/container memory limit when `MEM_LIMIT_MB` is not explicitly set, rather than assuming 512MB. This prevents the governor thresholds from being higher than the actual hosting plan.
- **Operational controls:** `/syncbooks import` and `/syncbooks resume` both resume from checkpoints; `/syncbooks status` reports page progress; `/syncbooks stop` requests a safe stop after the active page batch. `BOOK_SYNC_BATCH_PAGES=2` is documented in `.env.example`.
- **Known limitation:** The PDF is still re-downloaded to a streamed temporary file after a process restart; page extraction/OCR/index progress is resumed without repeating already committed pages. The actual Wispbyte plan, disk persistence and cgroup limit still need validation in the live process.
- **Validation:** Added tests for persistent checkpoints, hidden partial books, sequential low-resolution OCR, safe stop/status commands, cgroup memory auto-detection and conservative two-page batches. CI is being run against the latest main commit.
- **Passing CI:** GitHub Actions run #318 (`46288941066`) passed on the low-memory importer batch: Python compilation, all 174 unit tests, JavaScript syntax, extracted Mini App JavaScript and JSON validation. This includes tests for single-worker OCR, persistent resume checkpoints, safe stop/status controls, hidden partial sources, cgroup-aware memory detection and two-page batch defaults.
- **Deployment boundary:** The new importer and controls are committed to GitHub `main`. The production host was restarted by the owner, but no authenticated Wispbyte process/SQLite access is available from this session, so the updated code has not yet been confirmed running in production and no book has been imported by this change.

## 2026-11-30 — Stop guessed curriculum-index answers and resolve subjects before retrieval

- **Owner-reported failure:** Telegram screenshots showed the bot inventing a generic first topic in Arabic grammar for an unspecified “sixth preparatory” book, then describing the first mathematics chapter as elementary arithmetic instead of identifying the actual sixth-scientific chapter.
- **Root cause 1 — missing subject context:** General Telegram chat mode passed an empty subject to _ask_one. search_textbook_chunks could infer a subject internally, but the answer prompt, cache key, and no-book source note still used the original empty value. The model therefore answered without the inferred subject context.
- **Root cause 2 — missing production source:** The current 2026–2027 mathematics candidate is 140 pages and remains pending because its available download route is not a directly verifiable PDF. The older 240-page candidate is correctly excluded. With no accepted indexed mathematics book, retrieval returned no passages.
- **Root cause 3 — unsafe catalogue fallback:** Curriculum-index questions (chapter titles, first topics, and book contents) were sent through the general-knowledge fallback. This allowed a language model to fabricate chapter descriptions instead of asking for the subject or a source.
- **Code changes:** Added resolve_study_subject and use it before cache/search/prompt construction, including for follow-up context. The effective subject now also controls the no-book source note. Added a narrow curriculum-catalogue guard: an unspecified subject triggers a clarification; unsupported chapter/subject records request the book index or opening pages instead of guessing. Added one limited 2026–2027 sixth-scientific mathematics record for chapter one (“الأعداد المركبة”), with only a brief introductory description, sourced from the current educational catalogue and explicitly labelled as catalogue metadata—not text extracted from an indexed PDF. Explicit literary-track requests are not answered from the scientific record. A one-word student reply (such as “رياضيات”) after the bot asks for the subject is connected to the pending catalogue question.
- **Cache safety:** Bumped CURRICULUM_PROFILE to v5 so answers cached under the old routing/prompt profile are not reused.
- **Regression coverage:** Added tests/test_curriculum_catalogue.py for subject inference, preserving explicit subject selection, ambiguous first-topic clarification, the mathematics chapter-one outline, unsupported chapter abstention, and integration into _ask_one. Updated the existing cache-profile tests to v5.
- **Documentation:** Updated README to state that curriculum-index questions cannot be filled with guesses and that catalogue metadata is not a substitute for a verified PDF.
- **Validation:** The first PR CI run (`46436934077`) caught a test case where a short reply naming two subjects was incorrectly treated as one. Tightened the clarification detector to require exactly one matched subject. The rerun (`46437203742`) passed: Python compilation, all 195 unit tests, JavaScript syntax, extracted PWA JavaScript syntax, and JSON asset validation.
- **Production boundary:** No Wispbyte process or SQLite database was accessed, no PDF was downloaded or imported, and no production deployment was performed. The mathematics PDF still needs to be obtained from a verifiable source and indexed before the bot can teach its worked examples and exact textbook wording.
- **Follow-up source check:** A separate Dirasaty student-book attachment was opened for comparison. Its PDF has 240 pages and the printed front matter identifies 1446 AH / 2024 CE; it is not the current 140-page 2026–2027 candidate and must not be substituted. The current candidate remains pending until its own PDF can be verified.


## 2026-11-30 — Keep chapter context on first-topic follow-up questions

- **Owner feedback:** The first answer in the screenshot correctly identified chapter one as “الأعداد المركبة”; the follow-up “وشنو اول موضوع بالفصل” incorrectly returned a generic invented explanation.
- **Root cause:** Two routing gaps combined: the main answer path bypassed the curriculum catalogue guard for generic follow-ups, and the exact wording “وشنو اول موضوع بالفصل” could be classified as a new study question rather than a follow-up. Either path sent it to the general LLM even though the prior turn contained the chapter and subject.
- **Verified catalogue item:** The 2026–2027 mathematics catalogue lists chapter one as “الأعداد المركبة” and its first lesson as “الحاجة الى توسيع مجموعة الاعداد الحقيقية”. This is catalogue metadata only; the 140-page PDF is still not imported or verified inside the bot. The code labels the short concept explanation as general teaching text, not a textbook quotation.
- **Code changes:** Added is_curriculum_catalogue_followup(question, recent), which only recognizes first-topic/first-lesson wording when the prior user message is itself a supported curriculum chapter question. Such wording is explicitly routed as a follow-up even if the generic intent classifier says “study”, then handled using the combined previous question. Normal follow-ups such as “وضح أكثر” continue through the existing explanation path. The first lesson response now gives its actual title and explains why the real numbers are extended (for example, x² = -1 has no real solution, so the imaginary unit i is introduced with i² = -1).
- **Cache safety:** Bumped CURRICULUM_PROFILE to v6 so any cached answer using the older catalogue behavior is not reused; updated cache-profile regression tests.
- **Regression coverage:** Added tests for the exact two-message sequence shown by the owner, the first lesson title, and negative controls ensuring ordinary follow-ups are not captured.
- **Validation:** GitHub Actions run 46441681918 passed on commit 7a888d80b273f13d4222fcd192bab6625d841278: Python compilation, all 197 unit tests, JavaScript syntax, extracted PWA JavaScript syntax, and JSON assets. No Wispbyte restart or production database access has occurred.


## 2026-11-30 — Start the owned educational-AI foundation

- **Owner direction:** Move beyond a thin provider-key chatbot toward an Iraqi curriculum-grounded educational AI system, including a future owned/fine-tuned model.
- **Repository audit (initial):** Confirmed the current product is a single large `bot.py` Telegram/web application, SQLite-based textbook ingestion, several external LLM provider integrations, and a PWA. `requirements.txt` contains only lightweight bot/PDF dependencies; there is no existing dedicated model-training stack or owned model artifact in the repository.
- **Important distinction:** Existing retrieval, prompts, curriculum catalogue safeguards, and provider routing are useful foundations, but they are not model training. No model has been trained in this change.
- **Architecture plan:** Added `AI_DEVELOPMENT_PLAN.md` defining a staged path: audit current pipeline; build a held-out curriculum benchmark; strengthen verified textbook retrieval; prepare reviewed/permission-aware training data; benchmark open-weight multilingual/Arabic base models; run LoRA fine-tuning on suitable GPU infrastructure; deploy behind a separate authenticated model service with shadow testing and rollback.
- **Data/privacy safeguards:** Do not train on private student chats by default; do not use unverified OCR or model-generated answers as ground truth; preserve book edition/page provenance; keep secrets and production database exports out of Git.
- **Hosting safeguard:** Do not train or run heavy inference on Wispbyte without measured capacity. Previous import overloads make that host unsuitable for training; GitHub access does not include production DB, secrets, host metrics, or GPU resources.
- **Next engineering task:** Continue the code audit to map prompt assembly, retrieval, cache, context, provider routing, and SQLite schema; then add a deterministic offline evaluation harness before changing model behavior.
- **Validation:** Documentation-only change. No code, dependencies, production data, or deployment were changed. No training run was performed.


## 2026-11-30 — Add first offline evaluation harness for the owned educational AI

- **Pipeline audit findings:** `bot.py` currently combines SQLite FTS5 lexical retrieval, Arabic normalization/token matching, source/edition filters, prompt construction, student-scoped conversation history, cache handling, and fallback routing across external providers. This is a useful retrieval/application foundation, but it is not a trained or owned model. No embedding index or model-training pipeline is currently present.
- **Evaluation foundation:** Added `ai_eval/case.schema.json` and `ai_eval/README.md` to define a traceable benchmark format with subject, grade, track, split, expected answer points, source edition/page, abstention expectations, and human-review provenance.
- **Offline evaluator:** Added `tools/evaluate_educational_ai.py`, a standard-library-only JSONL validator and screening evaluator for required-phrase coverage, abstention agreement, and exact source/page citation metadata. It explicitly warns that these metrics do not establish semantic correctness.
- **Regression tests:** Added `tests/test_ai_evaluation.py` for provenance enforcement, duplicate IDs, invalid splits, missing predictions, unknown prediction IDs, and metric calculation.
- **CI:** Expanded Python compile validation to include `tools/`.
- **Data safeguards:** The benchmark is intentionally not populated with guessed sixth-scientific facts. Only teacher-reviewed examples with permitted, page-verifiable sources should enter it. Student chats are not training data by default.
- **Training boundary:** No model training, GPU job, external model download, production DB access, Wispbyte deployment, or student-data export occurred. The constrained bot host is not a training environment.
- **Next:** Run CI for this branch, then expand the audit into the provider/prompt/retrieval interfaces and add reviewed benchmark cases once official textbook PDFs and human-verified answers are available.


## 2026-11-30 — Add parallel reviewed-AI orchestration and monitoring foundation

- **Owner decisions:** Both monitoring surfaces (web and Telegram); parallel model/provider execution; reviewed-only knowledge approval.
- **Implementation:** Added an isolated bounded parallel pipeline for deterministic stages and explicitly configured model adapters. Added environment-only adapters for OpenAI-compatible APIs, Anthropic, and Gemini; importing the package makes no network calls and no credentials are stored in Git.
- **Decision safety:** Provider agreement creates only a candidate for human review; provider disagreement is routed to conflict review. Neither agreement nor model output is an approval or training label.
- **Knowledge governance:** Added a separate SQLite review queue requiring subject, question, proposed answer, evidence, source title, edition, page, and a named reviewer. Student identifiers and raw chat-history fields are rejected.
- **Monitoring:** Added aggregate-only audit events (question digest and stage/provider statuses, never raw questions or answers), read-only HTML monitoring, and Telegram-friendly text summaries. Remote web binding requires a bearer token; localhost is the default.
- **Tests/CI:** Added tests for parallel agreement/disagreement, bounded worker settings, audit privacy, provenance-required review, student-data rejection, and both monitoring summaries. Python compile CI now includes the educational_ai package.
- **Important integration boundary:** This foundation is intentionally not wired into live ask-one handling, Telegram owner review commands, or the existing PWA yet. It does not send production student traffic to multiple providers, change production SQLite, deploy to Wispbyte, or train model weights. Those require a separate integration and acceptance pass.
- **PR:** Draft PR #56 is stacked on the existing educational AI foundation PR #55; neither PR is merged. GitHub Actions validation is queued/running for PR #56.


## 2026-11-30 — Add API-key-free local model connectivity

- Added no-key inference adapters for Ollama (`/api/chat`) and llama.cpp (`/v1/chat/completions`) using local/self-hosted HTTP endpoints.
- `OLLAMA_MODELS` and `LLAMA_CPP_MODELS` allow multiple local models to be discovered as separate providers for the existing bounded parallel pipeline. No Authorization header or API credential is used by these adapters.
- Added endpoint validation (HTTP(S) only; reject embedded username/password), mocked adapter tests, multi-model discovery tests, and no-API-key discovery coverage.
- Runtime constraint: the inference server must already be running and reachable from the bot host. `127.0.0.1` means the bot host itself. This code does not install Ollama, download model weights, or provision compute. Wispbyte's current resource limitations mean an Ollama daemon/model should not be assumed to fit there; a separate machine/server with a reachable private endpoint may be required.
- Live bot integration remains disabled: `_ask_one` still uses the existing provider router. This PR only adds the no-key local adapters to the educational AI provider registry and pipeline foundation; no student questions are sent to them yet. Do not configure a public unauthenticated model endpoint.

- Follow-up validation note: the first CI attempts caught escaped-newline formatting in the new tests; the test source was corrected to use real line breaks before the current validation run.


## 2026-11-30 — Enforce the parallel AI pipeline response deadline

- **Issue found during review:** The pipeline used a `ThreadPoolExecutor` context manager. Even after `as_completed(..., timeout=...)` raised a timeout, leaving the context manager called `shutdown(wait=True)`, so a slow provider could still hold the caller until its worker finished. The advertised pipeline deadline therefore did not bound response latency.
- **Fix:** Explicitly shut down the executor with `wait=False, cancel_futures=True` after collecting completed work and marking unfinished tasks as timed out. Queued tasks are cancelled; already-running provider calls are not forcibly killed and remain bounded by their own request-level timeout.
- **Regression test:** Added a slow-provider test asserting the pipeline returns close to its configured deadline and records a timeout.
- **Safety:** This changes only the open PR #56 feature branch. It does not connect the pipeline to the live bot, alter production settings, merge any PR, or deploy anything.
- **Validation:** GitHub Actions is expected to run the updated suite; the new test has not yet been confirmed by CI at the time of this log entry.


## 2026-11-30 — Add a reproducible teacher-reviewed LoRA training path

- **Data exporter:** Added `tools/export_reviewed_sft.py`. It reads only rows with `status='approved'` from the isolated review queue, requires answer/evidence/source/edition/page and reviewer provenance, rejects nested student/private-data fields, and never reads student conversation history.
- **Leakage safeguards:** Identical normalized questions stay in one deterministic split. One or two independent question groups do not fabricate a test set; three or more groups are distributed across train/validation/test. The training runner never reads the held-out test split.
- **Training runner:** Added optional CUDA-only LoRA/QLoRA fine-tuning in `training/train_lora.py`. It requires an explicit base-model ID, minimum reviewed-example counts, a fixed seed, and records the dataset SHA-256, hyperparameters, and evaluation metrics in a manifest. No model choice or training result is assumed.
- **Dependency isolation:** Training dependencies are in `training/requirements*.txt`, not the production bot requirements. CI compiles the training scripts and tests the exporter without installing ML frameworks or using a GPU.
- **Tests:** Added tests for approved-only export, provenance, private-field rejection, and split grouping/distribution.
- **Compute reality:** No local computer or guaranteed free GPU is available to this workflow. Colab/Kaggle free GPU access may be used interactively when available, but neither is a persistent or guaranteed training server. A notebook owner must sign in and supply the reviewed JSONL file; repository access alone cannot access their cloud session.
- **Training status:** No approved production review DB was accessible, no training dataset has been exported from production, no base model was selected, and no weights were downloaded or trained. No adapter is claimed.
- **Safety:** This work is on a new draft feature branch stacked on PR #56. No production route, production database, secret, merge, or deployment was changed.


## 2026-11-30 — Tighten private-network validation for no-key model endpoints

- **CI regression found:** The Python runtime classified the documentation-only IPv4 range 203.0.113.0/24 as `is_private`, so the previous endpoint guard accepted a non-routable test address that should be rejected.
- **Fix:** Restrict literal IPv4 endpoints to loopback and RFC1918 ranges; restrict literal IPv6 endpoints to loopback and unique-local fc00::/7. Keep the documented local hostnames supported.
- **Validation status:** The failing assertion from CI run 46460215876 is addressed in code. A fresh CI result for the updated branch has not yet been returned.


- **Dataset minimization:** The exporter requires the teacher-verified evidence excerpt but no longer copies the excerpt verbatim into model training targets. It retains only a SHA-256 integrity hash alongside source/page/reviewer metadata, reducing copyrighted-text reproduction risk while keeping provenance auditable.

## 2026-11-30 — Filter eligible textbook editions before retrieval ranking

- **Bug fixed on the PR #57 stack:** `search_textbook_chunks()` previously asked the general FTS search for its top 14 matches and only then discarded ineligible/older editions. A cluster of old-edition hits could therefore crowd out every match from the latest student textbook.
- **Change:** Resolve eligible current-edition student-book source IDs first, then pass those IDs into `search_chunks()` so both FTS5 and LIKE fallback constrain the candidate set before their result limits and ranking. The subject, book-kind, content-type exclusions, and existing answer ordering remain in place.
- **Regression coverage:** Added a synthetic crowded-result case with 14 older-edition hits ahead of a current-edition hit; it asserts that only the current edition's source ID reaches retrieval. Updated retrieval test doubles for the new optional source filter.
- **Validation:** Source and test edits are committed to the PR #57 head. GitHub Actions/check-runs are not yet visible for the latest commit; the suite has not been claimed as passing. No production DB was accessed, no bot traffic was changed, and no merge/deploy occurred.

## 2026-11-30 — Strengthen textbook retrieval and reviewer data quality

- **Consistent source snapshot:** `search_textbook_chunks()` now reads eligible source metadata once, derives the latest accepted edition from that same snapshot, and passes only its source IDs into retrieval. This avoids a second database read that could observe a different index state during a textbook sync.
- **SQL-level regression tests:** Added SQLite-backed tests for both FTS5 and the LIKE fallback. Each fixture places 14 old-edition chunks ahead of one current-edition chunk and asserts that source-ID filtering returns the current-edition passage. The earlier high-level crowded-result test remains as a separate guard.
- **Teacher review guide:** Added `ai_eval/REVIEWER_GUIDE.md` with curriculum/edition verification, independent calculation checks, subject-specific review points, citation honesty, abstention criteria, privacy, copyright, and split hygiene. Linked it from the evaluation README.
- **Validation status:** The latest commits do not yet have a GitHub Actions run/check result. A previous CI failure on an older commit concerned public-IP validation for local model endpoints; later commits fixed that guard, but the new retrieval tests still need a fresh CI run. No local full-suite result is claimed.
- **Production safety:** No student chat history or production database was accessed; no live route, default provider, merge, or deployment was changed.


## 2026-11-30 — Rebase training PR validation onto current main

- Reconciled the training branch with the latest main history using a two-parent merge commit; retained the training exporter, reviewer guide, LoRA runner, and textbook retrieval changes while bringing in the dashboard deployment files.
- Retargeted PR #57 to main so its diff contains only the training/retrieval batch.
- A fresh CI run is required for this updated head; no training execution or model artifact is claimed.
