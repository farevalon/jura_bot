---
status: approved
---

# 0024 – Local mode stays on the machine: no network access beyond loopback at runtime

## Status

Accepted. Makes the "nothing leaves the laptop" promise of local mode (ADR-0003, ADR-0013) a checked rule.

## Date

2026-12-08

## Context

In local mode jura_bot promises that documents, questions and answers stay on the user's computer. The user guide says so, the DPIA relies on it, and pseudonymization (ADR-0003) is a second line of defence, not the first. A review of the code and of the libraries it loads found that the promise held for user content but not for network access as such:

1. **`tldextract`**, used by Presidio's e-mail recognizer, downloads the public suffix list from publicsuffix.org the first time an e-mail address is checked, and caches it in the home directory. This had happened on the development laptop on 2026-12-03 (`~/.cache/python-tldextract`). No user data is sent, but it is internet access during ingestion.
2. **Presidio downloads a missing spaCy model on its own** (`spacy.cli.download`) when the NLP engine starts, so jura_bot's "models missing" error never appeared.
3. **LangChain sends every model call to LangSmith** when `LANGSMITH_TRACING` or `LANGCHAIN_TRACING_V2` is set in the user's environment, for example by another tool. The prompts are pseudonymized, but this is an external tracing service, which ADR-0013 excludes.
4. **Ollama "cloud" models** (names ending in `-cloud`) are offered through the same local Ollama API but run on ollama.com. A user could pick one in the developer-mode dropdown or with `--model`.
5. **The Ollama URL** (`JURA_OLLAMA_BASE_URL`) accepted any host, so local mode could be pointed at a server on the network.
6. **The cross-encoder reranker** (off locally by default) downloads its model from Hugging Face on first use and asks the Hub for updates.

Chroma was already safe: anonymous telemetry is off, and jura_bot always supplies its own embeddings, so Chroma's default embedding model is never downloaded.

## Decision

**At runtime, local mode connects only to the loopback interface** (127.0.0.0/8, `::1`, `localhost`), which in practice is Ollama on `127.0.0.1:11434`. The rules live in `src/jura_bot/network.py`:

- `Settings` refuses a non-loopback `ollama_base_url` and an Ollama cloud model as chat or embedding model in local mode; `chat_model()` also refuses one given with `--model` or `--models`. The installed-model list hides models with `remote_host` or `remote_model` (they would otherwise appear in the developer-mode dropdown).
- The pseudonymizer replaces `tldextract`'s extractor with one that has no download URLs and no disk cache, so it uses the suffix list bundled with the package.
- The pseudonymizer checks that the spaCy models are installed before Presidio starts, and fails with "run `jura-bot doctor --install-models`" instead of downloading.
- Every chat-model call runs inside `langsmith.tracing_context(enabled=False)`, whatever the environment says. This applies in both modes (ADR-0013).
- In local mode the reranker loads with `local_files_only=True`: the model must already be in the Hugging Face cache, and the Hub is never contacted.

**Downloads are explicit set-up steps run by the user:** `ollama pull`, and `jura-bot doctor --install-models` (spaCy models, and the reranker if it is switched on). `jura-bot doctor` reports "Network: local mode stays on this machine".

**Tests** (`tests/security/test_local_offline.py`, REQ-PRIV-007) refuse every non-loopback connection and name lookup at the socket level and run the local pipeline under it, from ingestion to the assessment with the reranker. Each library above is also tested on its own, because a cache filled by an earlier run would hide a download. A sanity test checks that the guard does catch `tldextract`'s default download.

## Consequences

- The promise in the user guide and the DPIA is enforced in code and tested in CI.
- Local mode cannot use a shared Ollama server on the network; that is cloud mode's job, where the Ollama container is reached by its service name.
- A user who turns the reranker on locally must run `jura-bot doctor --install-models` once (with the internet), otherwise the assessment fails with a clear error.
- The socket-level test sees Python code only. Native libraries (Chroma's Rust core, ONNX Runtime) are not covered by it; they are checked by review: Chroma is used as an embedded `PersistentClient` with telemetry off and no embedding function.
- Things outside jura_bot are not covered: the Ollama application checks for its own updates, and Windows and the browser have their own network traffic. The user guide's installation page names Ollama's settings for this (phase 6 installer).

## Alternatives considered

- **Set `HF_HUB_OFFLINE`, `TLDEXTRACT_PUBLIC_SUFFIX_LIST_URLS` and the LangSmith variables in the process environment.** This depends on the order of imports and on cached values in the libraries, and it changes the environment of everything else in the process. The explicit arguments used above do not.
- **Block the network for the whole process** (a socket hook in production). Fragile with native code and confusing to debug; kept for the tests, where it is the evidence.
- **Rely on pseudonymization alone.** It protects the content, but "no internet" is a separate promise to the user and to the DPIA, and it also covers metadata such as the time and frequency of requests.
