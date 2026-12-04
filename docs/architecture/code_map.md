---
status: approved
---

# Code map

A map of the code to find things fast. The tree at the bottom is **generated from the source at every docs build** (`scripts/code_map.py`), so it is always current. Every name links to its line on GitHub, and the descriptions are the first line of each docstring. In a terminal, `uv run python scripts/code_map.py` prints the same tree with line numbers.

## How data flows

```mermaid
flowchart TB
  subgraph entry["Entry points"]
    cli["cli.py"]
    ui["ui/ (PR 1e)"]
  end
  cli --> pipeline
  ui --> pipeline
  pipeline["pipeline.py<br/>Pipeline facade"]

  subgraph ingest["Ingest a document"]
    direction LR
    validate["ingestion/validate.py"] --> loaders["ingestion/loaders.py<br/>+ ocr.py"]
    loaders --> pseudo1["privacy/pseudonymizer.py<br/>whole document"]
    pseudo1 --> chunking["indexing/chunking.py"]
    chunking --> embed["indexing/embeddings.py"]
    embed --> store["indexing/vectorstore.py<br/>Chroma per user"]
  end

  subgraph assess["Assess an inquiry"]
    direction LR
    pseudo2["privacy/pseudonymizer.py<br/>inquiry"] --> issues["rag/assessment.py<br/>issues"]
    issues --> retrieval["rag/retrieval.py<br/>BM25 + dense, RRF"]
    retrieval --> llm["llm/client.py<br/>behind llm/guard.py"]
    llm --> citations["rag/citations.py<br/>verify quotes"]
    citations --> reveal["privacy/vault.py<br/>reidentify"]
  end

  pipeline --> validate
  pipeline --> pseudo2
  store -. "storage/meta.py, audit.py" .- pipeline
  retrieval -. reads .- store
```

## Where to change what

| You want to… | Start here |
|---|---|
| Detect a new kind of personal data | `plugins/de_law/recognizers.py` (or a new recognizer pack, `interfaces.RecognizerPack`) |
| Keep a legal term readable | `plugins/de_law/legal_terms.py` |
| Change how documents are read or validated | `ingestion/validate.py`, `ingestion/loaders.py` |
| Change chunking | `indexing/chunking.py` (`LEGAL_SEPARATORS`) |
| Change retrieval or thresholds | `rag/retrieval.py`, settings in `config.py` |
| Change what the model is told | `prompts/*.txt` (bump the version, ADR-0015) |
| Change the answer format | `rag/schemas.py`, then `rag/assessment.py` |
| Change citation checking | `rag/citations.py` |
| Add a model provider | `llm/client.py` (keep it behind `GuardedChatModel`) |
| Change a user-facing notice | `docs/ai-act/transparency.md` and `i18n/*.toml` together |
| Add a database column | a new numbered file in `migrations/<db>/` |

## Modules, classes and functions

<!-- code-map -->
