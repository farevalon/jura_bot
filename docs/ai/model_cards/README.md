# Model cards

One card per model used by Jura Bot, based on [template.md](template.md). Each card names the release it belongs to, and the CHANGELOG links back to it. Cards are reviewed at every minor release and whenever a model or provider changes.

File name: `<role>_<model-slug>.md`, for example `embedding_bge-m3.md`.

| Role | Model | Card | Status |
|---|---|---|---|
| Local LLM (generator) | `qwen3:8b` via Ollama, pinned by digest | [generator_qwen3-8b.md](generator_qwen3-8b.md) | proposed (draft; confirmed by the PR 1d evaluation) |
| Cloud LLM (generator) | OpenAI GPT-6 Luna via OpenRouter (phase 3) | [openai-gpt-6-luna.md](openai-gpt-6-luna.md) | planned |
| Judge model (eval) | TODO (phase 2): different from the generator; local Ollama by default | TODO | planned |
| Embeddings | `bge-m3` via Ollama, pinned by digest | [embedding_bge-m3.md](embedding_bge-m3.md) | in use since PR 1b (draft) |
| Reranker | bge-reranker-v2-m3 (local cross-encoder) | TODO (phase 2) | planned |
| NER (pseudonymization) | spaCy `de_core_news_lg`, `en_core_web_lg` | TODO (phase 2) | planned |
| OCR | Tesseract (`deu+eng`) | TODO (phase 2), optional | planned |

Licenses: [../../licensing.md](../../licensing.md).
