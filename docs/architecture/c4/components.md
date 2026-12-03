# C4 Level 3 – Components of the `jura_bot` core

```mermaid
flowchart TD
  apps["apps.local / apps.cloud"] --> ui["ui<br/>pages, i18n"]
  apps --> pipeline
  ui --> pipeline["pipeline.Pipeline<br/>ingest / assess"]
  cli["cli<br/>jura-bot"] --> pipeline
  pipeline --> loaders["ingestion.loaders<br/>validate, extract"]
  pipeline --> ocr["ingestion.ocr<br/>pypdfium2 + Tesseract"]
  pipeline --> pseudo["privacy.pseudonymizer<br/>Presidio + spaCy"]
  pseudo --> recog["privacy.recognizers"]
  pseudo --> vault["privacy.vault<br/>AES-GCM, per-user DEK"]
  pipeline --> chunking["indexing.chunking"]
  pipeline --> vstore["indexing.vectorstore<br/>Chroma, per user"]
  vstore --> emb["indexing.embeddings<br/>Ollama bge-m3"]
  pipeline --> assess["rag.assessment<br/>hybrid retrieval, verify citations"]
  assess --> vstore
  assess --> prompts["rag.prompts<br/>versioned prompt files"]
  assess --> guard["llm.guard<br/>PseudonymizationGuard"]
  assess --> vault
  guard --> pseudo
  guard --> factory["llm.factory<br/>ChatOllama / OpenRouter"]
  guard --> usage["llm.usage<br/>token and cost ledger"]
  pipeline --> auth["auth.users / auth.session<br/>argon2id, cloud only"]
  usage --> db["storage.db<br/>SQLite"]
  auth --> db
  vault --> paths["storage.paths"]
  vstore --> paths
  db --> paths
  pipeline --> config["config.Settings"]
  registry["registry<br/>entry points"] --> recog
  registry --> factory
  registry --> vstore
  plugins["plugins.de_law"] -.->|"jura_bot.recognizers"| registry
```

Explanation:

- **Entry points** (`apps`, `cli`) and the **UI** depend only on `pipeline.Pipeline`. The core never imports Streamlit.
- **Pipeline** orchestrates ingestion (loaders, OCR, pseudonymizer, chunking, vector store) and assessment (`rag.assessment`).
- **Privacy components** form the trust boundary: `privacy.pseudonymizer` produces `PseudonymizedText`, `indexing.vectorstore` and `llm.guard` accept only that type, and `llm.guard` re-scans outgoing payloads with the analyzer. `privacy.vault` is the only component that can re-identify, scoped to the current user.
- **LLM access** always goes through `llm.guard`; `llm.factory` selects ChatOllama (local) or OpenRouter (cloud); `llm.usage` records tokens, cost and prompt version.
- **Storage**: `storage.paths` is the only component that resolves filesystem paths (`DATA_DIR/users/<user_id>/...`).
- **Extension**: all components implement Protocols from `interfaces.py` (not drawn, every box depends on it); `registry` loads plugins from entry points `jura_bot.recognizers`, `jura_bot.llm_providers`, `jura_bot.vectorstores`.
- Optional components: export of assessments to DOCX/PDF (`[export]` extra); its module location is Open – see ROADMAP.

See also: [arc42 chapter 5](../arc42.md#5-building-block-view).
