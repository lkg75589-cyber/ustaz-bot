# Parallel educational AI, reviewed knowledge, and monitoring

This is an isolated foundation. It does not change the live bot path, production SQLite database, or hosting configuration.

- Parallel deterministic stages and configured model providers run concurrently with bounded workers and deadlines. Model agreement is never treated as proof.
- New knowledge requires question, proposed answer, evidence, source title, edition, page, and a named human reviewer. Student identifiers and raw chat-history fields are rejected.
- Web monitoring is read-only and defaults to localhost. Remote binding requires a bearer token of at least 24 characters. A Telegram-friendly summary is available as text.

**API-key-free local model support:** Ollama is supported through OLLAMA_BASE_URL (default http://127.0.0.1:11434) and a comma-separated OLLAMA_MODELS list, for example qwen2.5:3b,llama3.2:3b. llama.cpp is supported through LLAMA_CPP_BASE_URL (default http://127.0.0.1:8080) and LLAMA_CPP_MODELS (or LLAMA_CPP_MODEL). These local OpenAI-compatible/Ollama endpoints require no API key. Every configured local model is added as a separate parallel provider. The endpoint must be reachable from the machine running the bot; localhost refers to that machine, not the student's phone or this GitHub repository. No local inference server is installed or started by this code. For safety, unauthenticated endpoints are restricted to localhost or private-network hosts; do not expose an inference endpoint publicly.

Optional hosted adapters remain available only when separately configured: OpenAI-compatible uses OPENAI_BASE_URL, OPENAI_API_KEY, OPENAI_MODEL; Anthropic uses ANTHROPIC_API_KEY, ANTHROPIC_MODEL; Gemini uses GEMINI_API_KEY, GEMINI_MODEL. No secrets are committed and no provider is called just by importing the package. External parallel calls have cost and privacy implications; operator approval is required before live student traffic is sent to multiple providers.

Integration example: call run_parallel_pipeline with independent intent, curriculum, retrieval, and verification stage callables, providers=configured_providers(), a bounded timeout, and an audit path. The audit stores a question digest and aggregate statuses only, never raw questions, answers, or student IDs.

Run the monitor with python -m educational_ai.monitor --events data/educational_ai_events.jsonl or add --telegram for a Telegram-friendly summary. To expose it remotely, use --host 0.0.0.0 and a strong --token.

Current boundary: this PR adds orchestration, local and optional hosted provider adapters, a review queue, tests, and monitoring utilities. It intentionally does not switch _ask_one or send live student traffic to external models yet. A follow-up must wire current textbook retrieval and owner-only Telegram review commands, then integrate the web view into the existing PWA behind owner authentication. Benchmark progress must use the fixed teacher-reviewed ai_eval dataset. No model weights are trained by this work.
