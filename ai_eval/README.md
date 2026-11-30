# Educational AI Evaluation

This directory holds the versioned, teacher-reviewed benchmark for الأستاذ الذكي. The benchmark is intentionally empty until trusted examples with traceable textbook evidence are reviewed; do not seed it with model-generated answers or guessed curriculum facts.

## Case format

Store one UTF-8 JSON object per line in a `.jsonl` dataset. Each case must include:

- Stable `id`, `split` (`train`, `validation`, or `test`), subject, grade, track, question, expected answer points, and a source record.
- Source title, edition/year, and page. Use `catalogue_metadata` as source_type only for catalogue claims; do not present it as a textbook quotation.
- Optional acceptable answer variants and expected abstention flag.
- Reviewer and review date for provenance.

The schema is in `case.schema.json`. Keep related paraphrases/question variants in the same split to avoid leakage. Keep the held-out `test` split untouched during prompt tuning and training.

## Prediction format

A predictions JSONL file contains one record per case:
`{"case_id":"...","answer":"...","abstained":false,"citations":[{"title":"...","edition":"...","page":12}]}`

Run:

```bash
python tools/evaluate_educational_ai.py --dataset ai_eval/cases.jsonl --predictions predictions.jsonl
```

The evaluator reports structural coverage, simple required-phrase coverage, abstention agreement, and citation metadata agreement. Phrase coverage is only a screening metric: it is not a substitute for a teacher's semantic correctness review, mathematical verification, or curriculum expertise.

## Human review

Follow [`REVIEWER_GUIDE.md`](REVIEWER_GUIDE.md) before approving any item. It defines source verification, independent mathematical checking, curriculum matching, abstention cases, and rejection criteria.

## Privacy and quality

- Never put student names, Telegram IDs, private chats, API keys, or production database exports in benchmark files.
- Use official/current student books or other material the project is permitted to use.
- Every expected answer point must be checked by a human reviewer and linked to page-level provenance.
- Do not count unverified OCR or generated model responses as ground truth.
- Keep training and validation data separate from held-out test data.
