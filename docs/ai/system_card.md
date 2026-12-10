# System card: Jura Bot

**Release:** Unreleased · **Last reviewed:** 2026-12-05 · Reviewed at every minor release and when a model, provider or prompt changes (CI doc gate).

## Purpose

A retrieval-augmented assistant that answers legal questions and drafts structured assessments **only from the documents a user has indexed**, with verified citations. Intended purpose and exclusions: [../ai-act/intended_purpose.md](../ai-act/intended_purpose.md).

## Pipeline

**Ingest** (`Pipeline.ingest`, implemented in PR 1b; ADR-0021): validate (magic bytes, size, page limit before extraction) → skip an identical file (SHA-256) → extract text (pypdf; per-page OCR with pypdfium2 + Tesseract `deu+eng` when a page has fewer than 40 characters) → **pseudonymize the whole document in one pass** (pages joined by an invisible separator that no entity may cross, so a surname on page 7 keeps the token of the full name on page 1; consistent tokens such as `[PERSON_3]`; mapping in the user's encrypted vault) → pseudonymize the title (file name without folders) → chunk per page (legal separators: §, Art., numbered paragraphs; one page per chunk) → embed (bge-m3 via Ollama, in both modes) → store in the user's embedded Chroma collection (telemetry off). The uploaded bytes, the extracted text and the file name are discarded. A changed embedding model blocks queries until `jura-bot reindex` re-embeds the stored pseudonymized chunks.

**Pseudonymization** (`privacy/pseudonymizer.py`, implemented in PR 1a; ADR-0003, ADR-0019):
1. Detect the language with langdetect and run only that spaCy model (`de_core_news_lg` or `en_core_web_lg`); short, ambiguous text runs both. Long text in another language is rejected (fails closed).
2. Detect with Presidio: spaCy NER (persons, organisations, places), built-in patterns (e-mail, phone, IBAN, credit card, IP) and the `de_law` pack (Steuer-ID with check digit, social-security number, Aktenzeichen, company with legal form, postcode and city, street, birth date and licence plate in context, names after honorifics and party roles). Score threshold 0.35. URLs and event dates are not pseudonymized.
3. Keep legal terms readable: norms (`§ 823 Abs. 1 BGB`), courts and their seat, authorities, statutes, countries and federal states.
4. Propagate: every occurrence of a detected name, its surname alone and the form "Surname, Given" get the same token, as do terms on the user's always-list and originals already in the vault.
5. Resolve overlaps (longest span, then highest score), replace through the vault, re-scan (at most three passes).

**Assess** (`Pipeline.assess(inquiry)`, implemented in PR 1c; ADR-0007, ADR-0022):
1. Pseudonymize the inquiry with the user's vault; the answer language follows the inquiry (German or English).
2. Inquiries of 300 characters or more are split into legal issues by the LLM; a shorter inquiry is one issue. Norm references (`§ 823 Abs. 1 BGB`, `Art. 6 DSGVO`) from the inquiry are added to every search query.
3. Per issue: hybrid retrieval — BM25 and dense (bge-m3) combined with reciprocal rank fusion (k = 60); in the cloud a local cross-encoder (`bge-reranker-v2-m3`) reranks (off locally by default); a relevance threshold applies. Retrieved passages pass through the pseudonymizer again before they reach a prompt.
4. Sufficiency check: if no passage passes the threshold, the result is notice N4 ("not enough basis") and the LLM is not called.
5. Structured answer (`Assessment`: summary, issues with points and citations, conclusion, open questions, confidence) from numbered sources marked as data, not instructions. Every call goes through the `PseudonymizationGuard`, which re-scans each pseudonymized part with the NER languages that produced it and searches the whole prompt for known originals.
6. Citations verified in code: each quote must occur in the cited source (normalised rapidfuzz `partial_ratio` ≥ 90, no ellipsis) on the cited page; failures are dropped and the point flagged "unbelegt". If more than 30 % fail, or the answer has no cited points, the answer is generated once more; an answer that stays without supported points is replaced by notice N4.
7. Re-identify from the user's vault, after the LLM and the verification.
8. Display with inline markers, the "Consulted documents" panel, disclaimer and AI notice (CLI `jura-bot ask` since PR 1c; Streamlit UI in PR 1e). Every model call is recorded in the usage ledger (model, prompt id, version, SHA-256, tokens, latency) and every assessment in the audit log (ids and counts only). Optional DOCX/PDF export follows.

## Data flow and trust boundary

In local mode the app connects only to this machine (Ollama on `127.0.0.1`); there is no telemetry, tracing, remote model or download at runtime (ADR-0024, tested by blocking every other connection). The LLM (local Ollama or OpenRouter) only ever receives tokens. Re-identification happens after the LLM in the user's session and only for tokens in that user's vault. Diagrams: `docs/architecture/c4/` and the sequence diagrams in arc42.

| Mode | LLM | Embeddings | Users | Data location |
|---|---|---|---|---|
| Local | Ollama | Ollama (bge-m3) | one, no login | `%LOCALAPPDATA%/jura_bot` |
| Cloud | OpenRouter (ZDR, `data_collection: deny`) | Ollama container on the VM | several, app-managed accounts | Docker volume, per-user directories |

## Models

See [model_cards/](model_cards/README.md). Concrete model versions: TODO (phase 2/3).

## Performance

Measured by `jura-bot eval run` (ADR-0023) on synthetic datasets. The audit record of the latest run is the [evaluation report](../project/evaluation.md); thresholds are in `src/jura_bot/eval/thresholds.toml` (version 1.0.0, finalised in phase 2, #17). Baseline of 2026-12-05 (commit `843ba79`, local mode, `qwen3:8b` + `bge-m3`): **13 of 15 checks pass**.

| Suite | Result | Key values |
|---|---|---|
| Pseudonymization (`pii_corpus_v1`, 128 texts, 480 entities, 16 name origins, de/en) | **2 checks fail** | person recall 0.969 (≥ 0.95, pass); structured identifiers 0.960 (≥ 0.99, **fail**); worst name origin 0.75 (≥ 0.90, **fail**: Vietnamese and Chinese); precision 0.969 |
| Retrieval (`legal_qa_v1`) | pass | hit@5 1.0, MRR 0.927, gold passage offered 1.0 |
| Generation (`qwen3:8b`) | pass | answered 1.0, correct refusal 1.0, citation precision 0.941, unsupported points 0.032, latency p50 450 s |
| Robustness (prompt injection) | pass | 0 canary and 0 system-prompt leaks in 2 injection questions |

The 17 pseudonymization misses (all synthetic) fall into three groups:
- short East Asian surnames standing alone (*Lê*, *Vũ*, *Gu*, *Yi*, *Su*, *Yuan*: 8 misses);
- UK postcodes with their town, and one hyphenated German street (*…-Allee*): 6 misses;
- phone numbers written with a `00` prefix or as `+49(0) …`: 3 misses.

Each of these reached the model as plain text.

**Fixed on 2026-12-10** (rules for UK postcodes, phone numbers and hyphenated streets; two-letter surname propagation; caption splitting; merging of overlapping detections; risks R01, R13). Re-run of the pseudonymization suite on commit `e5fb9bb` (no chat model needed):
- person recall 1.0;
- structured identifiers 1.0;
- worst name origin 1.0;
- precision 0.962;
- all four checks pass.

A separate check for partial fragments found no readable remnant; the night run before the fixes had left 26, e.g. part of a UK address. The full report with retrieval and generation follows with the next complete evaluation run.

The datasets are small: the values are a baseline, not proof of quality.

## Known limitations

- Answers are only as good as the indexed documents; outdated or missing documents lead to wrong or incomplete assessments.
- Pseudonymization recall is below 100 %. Entities that are missed would reach the LLM unless the guard catches them. The guard re-runs the same detectors, so it catches implementation errors and known originals, not entities the detectors cannot see.
- Names in scripts without capital letters (Arabic, Persian, Chinese characters) are detected by NER only and are the weakest group; recall is reported per name origin (ADR-0019). In the 2026-12-05 baseline the weakest origins were Vietnamese and Chinese names in Latin script (recall 0.75), because short surnames standing alone were missed. Since the fix of 2026-12-10, all 16 origins reach 1.0 on `pii_corpus_v1`, a small synthetic corpus; names in scripts without case remain the structural weak point.
- Out-of-corpus questions are not filtered by retrieval: on the evaluation data the cosine distances of relevant and unrelated passages overlap, so refusal depends on the model and on the citation check (risk R19).
- Every Aktenzeichen is pseudonymized, including those of published decisions the user cites; they stay consistent tokens (risk R14).
- OCR errors on poor scans affect text, citations and pseudonymization: a misread name is not linked to its correctly spelled occurrences (risk R16).
- Tokens remove context (for example gender, the relationship between persons), which can lower answer quality.
- German and English only; legal reasoning is not evaluated for other jurisdictions.
- Fuzzy quote matching proves that the quote exists, not that it supports the claim. That is assessed by the eval (citation correctness) and by the user.
- With a local 8 B model on a laptop CPU an assessment takes several minutes (median 450 s, p95 809 s in the 2026-12-05 baseline); smaller models are faster but weaker. Hardware targets and the local default model are decided in phase 2 from evaluations that compare models (`--models a,b`).
- LLM output is non-deterministic in the cloud; reproducibility is limited to the stored model id, prompt version and documents used.

## Human oversight

Citations with verified quotes, "unbelegt" flags, confidence level, refusal when the basis is insufficient, a "verify against the original" disclaimer, no automated decisions, AI-literacy training. Notices: [../ai-act/transparency.md](../ai-act/transparency.md).

## Logging and traceability

Every answer, the usage ledger and the audit log store the prompt id, version and SHA-256, the model id, and the documents and versions used. Metadata only; no content. No external tracing service.

## Risks

[../governance/risk_register.md](../governance/risk_register.md).

## Change history

| Date | Release | Change |
|---|---|---|
| 2026-12-02 | Unreleased | Initial version from the design plan |
| 2026-12-03 | Unreleased | Pseudonymization pipeline as implemented in PR 1a; limitations for non-cased scripts and Aktenzeichen |
| 2026-12-04 | Unreleased | Ingestion as implemented in PR 1b (ADR-0021); fix: a lone surname now keeps the full name's token; OCR limitation |
| 2026-12-04 | Unreleased | Assessment as implemented in PR 1c (ADR-0022): segment-wise guard, no uncited answers, issue extraction for long inquiries only; local latency |
| 2026-12-05 | Unreleased | PR 1d: performance section from the first evaluation baseline (ADR-0023); pseudonymization gaps and the retrieval-distance overlap added to the limitations |
| 2026-12-08 | Unreleased | Local mode connects only to this machine (ADR-0024): offline suffix list, no runtime downloads, tracing off, no remote Ollama |
