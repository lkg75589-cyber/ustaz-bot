# Reviewed-data LoRA training

This is an optional, offline-first training path. It is **not** run by the bot or by CI.

## Data rules

1. Add examples to the isolated teacher review queue only when a teacher has checked the answer against an identified source, edition, page, and evidence excerpt.
2. Approve each item with a named reviewer. Pending/rejected items are never exported.
3. Export on a trusted environment that has access to the review-queue SQLite file:

```bash
python tools/export_reviewed_sft.py --db /secure/path/review.sqlite --output training/data/reviewed_sft.jsonl
```

4. The exporter rejects nested student/private-data fields, requires page-level provenance, groups identical normalized questions into the same deterministic split, and exports only approved records. Evidence excerpts are required and hashed for integrity but are not copied verbatim into model targets. It does not read bot conversation history.

Do not commit the database or generated training data to Git. Keep the held-out test split untouched.

## GPU training

The training runner requires an explicitly selected Hugging Face model and a CUDA GPU. It fails rather than silently attempting CPU training. No model is selected by default: compare candidate models on the Iraqi sixth-scientific benchmark first, and check the model's license and Arabic/Iraqi performance before choosing one.

Install a CUDA-compatible PyTorch build for the chosen runtime, then:

```bash
pip install -r training/requirements.txt
python training/train_lora.py \
  --model <approved-base-model-id> \
  --dataset training/data/reviewed_sft.jsonl \
  --output training/output/ustaz-lora
```

For 4-bit QLoRA, install training/requirements-qlora.txt and add --qlora. Model architecture may require changing --target-modules; inspect the base model before doing so.

The runner requires at least 10 training and 2 validation examples by default. It writes an adapter and training_manifest.json with the base model, dataset SHA-256, seed, hyperparameters, and evaluation metrics. It never consumes the test split.

## No personal computer / no paid GPU

A free hosted notebook is the practical route for an owner who has no local computer with a GPU. Google Colab's free GPU access is restricted, dynamic, and not guaranteed; its free runtimes can last at most 12 hours depending on availability. Kaggle documents free notebook GPU access, but availability can be queued and is not guaranteed either. The owner still needs to sign in, start a GPU notebook, and provide the reviewed dataset file; repository access does not grant us access to a private notebook account or its GPU.

Do not expose the review database or private student information to a hosted notebook. Upload only the minimal reviewed JSONL dataset after checking that it contains no private data. If a free GPU is unavailable, postpone weight training: continue improving RAG, evaluation, and the reviewed dataset rather than pretending a model was trained.

## Promotion gate

An adapter is experimental until it is evaluated against the untouched test split and a teacher-reviewed benchmark, compared with the current baseline, checked for citation correctness, unsupported-question abstention, math correctness, Arabic clarity, and regressions. Do not merge it into the production route merely because training loss decreased.
