# Live aggregate dashboard metrics

The GitHub Pages dashboard is static. The bot can now append a minimal local
JSONL event for each call to `ask_teacher`, but only when explicitly enabled.
Each event contains stage status and a coarse decision only. It never includes
request IDs, question hashes, student/chat identifiers, prompts, answers,
provider error text, or free-form user content.

## Enable on the bot host

Set these environment variables in the bot's deployment configuration:

```dotenv
DASHBOARD_METRICS_ENABLED=1
DASHBOARD_METRICS_PATH=/path/to/private-data/dashboard_events.jsonl
```

Choose a writable path outside the web root and outside any public/static
directory. The default is `data/dashboard_events.jsonl`; that runtime file is
ignored by Git. Monitoring is disabled by default and failures to append metrics
never interrupt a student's answer.

## Generate the Pages data file

On the bot host, after events have accumulated, run:

```bash
python tools/export_dashboard_metrics.py \
  --events /path/to/private-data/dashboard_events.jsonl \
  --output dashboard/data/metrics.json
```

Only the aggregate output file may be published. Never commit or expose the
private JSONL stream. The dashboard refreshes its static metrics file once per
minute; it does not receive individual events directly.

## Publish safely

The bot host needs an explicitly configured publishing path to update the
repository's `dashboard/data/metrics.json` and trigger the Pages workflow.
Use a narrowly scoped GitHub token stored as a deployment secret, or a separate
authenticated aggregate endpoint. Never put a token in source code, the public
dashboard, or the event stream. No token or production-host access is configured
by this change, so publishing remains a deliberate deployment step.

## What the counters mean

- `received`: a request entered the main answer function.
- `context`: the intent/context classification stage was reached.
- `retrieval`: textbook retrieval returned usable cited hits.
- `evidence`: at least one source reference survived answer citation filtering.
- `model`: the configured LLM path reported a provider; cached/catalogue answers
  are marked skipped. This is not labelled as parallel inference.
- `answer`: the answer function returned non-empty text.
- `error`: an exception escaped the answer function.
- `answered`: a non-empty answer was produced; this does not mean a human
  reviewer approved it.
- `parallel_ai` and `abstained` remain zero unless a future explicit event
  source reports those outcomes. They are not inferred from ordinary answers.

The exporter uses an allow-list of fields and ignores malformed lines. The
dashboard only receives aggregate counters.
