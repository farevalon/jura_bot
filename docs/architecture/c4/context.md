# C4 Level 1 – System Context

```mermaid
flowchart LR
  user(["Legal professional"]) -->|browser| app["Jura Bot"]
  admin(["Administrator"]) -->|"manage users, evals"| app
  app -->|"pseudonymized prompts only"| openrouter[("OpenRouter LLM API<br/>ZDR, no data collection")]
  app -->|"local inference / embeddings"| ollama[("Ollama<br/>LLM + embeddings")]
  docs[/"PDF, scanned PDF, TXT"/] --> user
```

**Jura Bot** is a legal RAG assistant. Legal professionals upload their documents (PDF, scanned PDF, TXT; German or English) and ask legal questions; they receive structured assessments with verified citations. Administrators (cloud mode) manage users, budgets and evaluation reviews.

External systems:

- **Ollama** – computes `bge-m3` embeddings in both modes (on the laptop locally, as a container on the VM in the cloud) and serves the LLM in local mode.
- **OpenRouter** – LLM API in cloud mode only, with zero data retention and `data_collection: deny`. It receives pseudonymized prompts only.

Trust boundary: personal data never leaves the user's session in original form. Everything sent to Ollama or OpenRouter is pseudonymized (see [ADR-0004](../adr/0004-pseudonymize-before-embedding-and-llm.md)).

See also: [containers](containers.md), [arc42 chapter 3](../arc42.md#3-system-scope-and-context).
