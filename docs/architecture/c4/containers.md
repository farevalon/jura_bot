# C4 Level 2 – Containers

The same `jura_bot` core runs in both deployments; only the entry point (`apps/local.py` or `apps/cloud.py`), the LLM provider and the surrounding infrastructure differ.

## Cloud deployment (VM with Docker)

```mermaid
flowchart LR
  browser(["Browser"]) -->|"HTTPS 443"| caddy["Caddy<br/>TLS, headers, rate limit"]
  subgraph VM ["VM - Docker, internal network"]
    caddy -->|8501| app["Streamlit app<br/>jura_bot core"]
    app --> ollama["Ollama<br/>bge-m3 embeddings"]
    app --> data[("Volume: per-user<br/>Chroma, vault.db, meta.db")]
    app --> users[("users.db, usage, audit")]
  end
  app -->|"pseudonymized only"| or[("OpenRouter")]
```

| Container | Technology | Responsibility |
|---|---|---|
| Caddy | Caddy | TLS termination (automatic certificates), security headers, rate limiting on the login path. Only container exposed publicly. |
| Streamlit app | Python 3.12, Streamlit, `jura_bot[ui,ocr,cloud]` | UI, auth, ingestion, pseudonymization, retrieval, guarded LLM calls, re-identification. |
| Ollama | Ollama | `bge-m3` embeddings on the internal network. |
| Per-user volume | Chroma + SQLite | One directory per user: Chroma collection, encrypted vault, document metadata. |
| Shared databases | SQLite | Users, usage/cost ledger, audit log (metadata only). |
| OpenRouter | External SaaS | LLM inference with ZDR; receives tokens only. |

Secrets (KEK, session signing secret, OpenRouter key) are Docker secrets mounted as files.

## Local deployment (Windows laptop)

```mermaid
flowchart LR
  icon(["Desktop icon"]) --> launcher["launcher.pyw"] --> app["Streamlit 127.0.0.1"]
  app --> ollama["Ollama local<br/>LLM + embeddings"]
  app --> tess["Tesseract OCR"]
  app --> data[("%LOCALAPPDATA%/jura_bot<br/>Chroma, vault, meta")]
```

| Container | Responsibility |
|---|---|
| launcher.pyw | Started by the desktop icon; starts Streamlit on loopback and opens the browser. |
| Streamlit app | Same core, `apps/local.py`, no login. |
| Ollama (local) | LLM and `bge-m3` embeddings. |
| Tesseract | OCR (`deu+eng`) for scanned pages. |
| Local data dir | Chroma, vault and metadata; KEK kept in Windows Credential Manager via `keyring`. |

See also: [components](components.md), [arc42 chapter 7](../arc42.md#7-deployment-view).
