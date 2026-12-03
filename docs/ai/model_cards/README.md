# Model cards

One card per model used by Jura Bot, based on [template.md](template.md). Each card names the release it belongs to, and the CHANGELOG links back to it. Cards are reviewed at every minor release and whenever a model or provider changes.

File name: `<role>_<model-slug>.md`, for example `embedding_bge-m3.md`.

| Role | Model | Card | Status |
|---|---|---|---|
| Local LLM (generator) | TODO (phase 2): Ollama model, pinned by tag and digest | TODO | planned |
| Cloud LLM (generator) | TODO (phase 3): OpenRouter model | TODO | planned |
| Judge model (eval) | TODO (phase 2): different from the generator; local Ollama by default | TODO | planned |
| Embeddings | bge-m3 (via Ollama) | TODO (phase 2) | planned |
| Reranker | bge-reranker-v2-m3 (local cross-encoder) | TODO (phase 2) | planned |
| NER (pseudonymization) | spaCy `de_core_news_lg`, `en_core_web_lg` | TODO (phase 2) | planned |
| OCR | Tesseract (`deu+eng`) | TODO (phase 2), optional | planned |

Licenses: [../../licensing.md](../../licensing.md).
