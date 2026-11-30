# Educational AI Foundation

## Goal

Evolve الأستاذ الذكي from a provider-routed chatbot into a curriculum-grounded Iraqi educational assistant, while keeping the Telegram/PWA product and existing student data intact.

This is an engineering roadmap, not a claim that a model has already been trained.

## Architecture

1. **Knowledge layer (RAG):** ingest verified student textbooks and approved curriculum material with subject, grade, track, edition, chapter, lesson, page, and extraction-quality metadata. Retrieve passages before generation; keep catalogue metadata distinct from PDF quotations. Prefer hybrid lexical retrieval first because it is lightweight and Arabic normalization already exists. Add multilingual embeddings behind an optional interface only after measuring their RAM/latency cost on the target host.
2. **Answer layer:** a model receives the student's question, resolved subject/track, relevant retrieved passages, conversation context, and a structured response contract. It must cite source/page when evidence exists, distinguish explanation from quotation, show uncertainty, and abstain rather than invent.
3. **Teaching layer:** reusable strategies for explanation, worked examples, hints, step-by-step mathematics, misconception diagnosis, and Iraqi Arabic communication. These are behavior policies and tested examples, not hard-coded curriculum facts.
4. **Evaluation layer:** a versioned, human-reviewed benchmark of real curriculum questions, expected answer points, acceptable variants, source/page evidence, and known failure modes. Track retrieval recall, factual correctness, citation correctness, abstention quality, math correctness, Arabic clarity, latency, and cost.
5. **Training layer:** build a clean, permission-aware dataset from approved textbook-derived examples and teacher-reviewed question/answer/explanation pairs. Fine-tune an open-weight Arabic/multilingual base model with parameter-efficient methods (e.g. LoRA) only after a benchmark and sufficient high-quality examples exist. Keep a held-out test set; never train on it.
6. **Serving layer:** keep heavy training and likely model inference off the constrained Wispbyte bot process. The bot should call a versioned model service over authenticated HTTPS; provider fallback remains available until the owned model passes acceptance tests.

## Data governance

- Use official/current student books and material the project owner is allowed to use.
- Preserve edition and page provenance for every training/evaluation example.
- Do not turn unverified OCR or model-generated answers into ground truth.
- Do not train on private student conversations by default. Any future feedback collection must be opt-in, minimized, de-identified, and reviewable.
- Keep secrets, raw student identifiers, and production database exports out of Git.
- Separate training, validation, and held-out evaluation splits by source/question family to reduce leakage.

## Phased implementation

### Phase 0 — audit (current)
Map the existing provider routing, prompt construction, retrieval/indexing, SQLite schema, chat memory, rate limits, and hosting constraints. Identify reusable components and missing test seams before refactoring.

### Phase 1 — measurable quality
Create a benchmark schema and evaluation runner that can run offline with deterministic fixtures. Add regression cases for subject/track resolution, follow-ups, retrieval grounding, citation/page accuracy, unsupported questions, and math answer checks.

### Phase 2 — curriculum knowledge
Verify one official book at a time, preserve page/chapter structure, improve Arabic-aware retrieval, and measure retrieval quality before changing generation models.

### Phase 3 — model adaptation
Compare suitable open-weight multilingual/Arabic models against the same benchmark. Build reviewed SFT examples, run LoRA experiments on suitable GPU infrastructure, compare against the unchanged baseline, and publish a model only if it improves held-out results without unacceptable regressions.

### Phase 4 — production rollout
Deploy the model as a separate service, shadow-test against the existing route, gradually route a small percentage of traffic, monitor latency/errors/cost, and keep rollback available.

## Acceptance gates

- No claim of training until a reproducible training run, dataset version, base-model identifier, hyperparameters, evaluation report, and model artifact are recorded.
- No model promotion based only on training loss or a few anecdotal chats.
- No production rollout without held-out benchmark improvement, safety/privacy checks, load tests, and a rollback path.
- No heavy training or full-book import on Wispbyte.

## Current known constraints

- The bot is currently a single large `bot.py` application with several external LLM provider integrations.
- `requirements.txt` contains only lightweight bot/PDF dependencies; no dedicated ML training stack is present.
- Existing textbook indexing is SQLite-based and designed for bounded, resumable ingestion.
- Wispbyte has previously been overloaded by book ingestion; it is not an appropriate place to train or host a large model without measured capacity.
- GitHub access does not provide access to Wispbyte runtime, production SQLite, secrets, or GPU resources.


## Phase 3 implementation — reviewed-data training pipeline

- `tools/export_reviewed_sft.py` exports only approved rows from the isolated teacher review queue. It requires answer + evidence + source title + edition + page + reviewer provenance, rejects nested student/private-data keys, and does not read conversation history.
- Related normalized question duplicates are grouped into the same deterministic split. With three or more independent question groups, train/validation/test are all populated; with fewer groups the exporter avoids fabricating independent holdout data.
- `training/train_lora.py` is an optional CUDA-only LoRA/QLoRA runner. It requires an explicit base-model choice, minimum reviewed sample counts, and writes a reproducibility manifest including dataset SHA-256 and evaluation metrics. The held-out test split is never loaded by the trainer.
- Heavy ML dependencies are isolated under `training/`; they are not added to the production bot requirements or Wispbyte image.
- No training has been run and no adapter/model artifact is claimed. The reviewed queue must first contain enough real teacher-approved examples; a free hosted GPU may be used when available, but it is not guaranteed.
