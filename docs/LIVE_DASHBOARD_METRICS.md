# Live aggregate dashboard metrics

The GitHub Pages dashboard is static. It cannot read the bot's private filesystem.
This exporter converts the bot's existing audit JSONL into the dashboard's public
aggregate schema. It deliberately copies no request ID, question hash, student
identifier, question, answer, prompt, or free-form error text.

## Export on the bot host

After the bot's audit writer has recorded events, run:

```bash
python tools/export_dashboard_metrics.py \
  --events data/educational_ai_events.jsonl \
  --output dashboard/data/metrics.json
```

The output can be served by a separate authenticated/approved metrics endpoint,
or committed to the Pages source by a deployment process you control. Do not
commit the private JSONL audit file. Do not expose the bot's data directory.

## Important current integration boundary

This exporter consumes events already written by
`educational_ai.pipeline.run_parallel_pipeline(..., audit_path=...)`.
It does not silently turn on audit logging, change Telegram routing, or collect
student conversations. The production bot must explicitly enable that pipeline
and provide an audit path before this file can show live activity. The dashboard
must only receive the generated aggregate `metrics.json`.

## Decision semantics

`candidate_for_review` is not counted as an answered question. Only explicit
`answered` or `approved` decisions increment the answered counter. A source
counter increments only when a retrieval/evidence stage reports `ok`.
