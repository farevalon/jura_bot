# Intended purpose

> **Requires legal review.** This document provides structure, not legal advice. Status of AI Act harmonised standards/timelines last checked: 2026-12-02.

This document records the intended purpose of Jura Bot (AI Act Art. 3(12)). The risk classification in [risk_classification.md](risk_classification.md) depends on it. If the purpose or the users change, update both documents and review the classification again.

## System in one sentence

Jura Bot is a retrieval-augmented research assistant. It answers legal questions and drafts structured assessments only from documents that the user has indexed, and it shows the passages it consulted.

## Intended users

| User group | Deployment | Description |
|---|---|---|
| Legal professionals | Local (Windows laptop), Cloud | Lawyers, in-house counsel, legal staff and researchers at institutions that run Jura Bot. They have legal training and can check the answers against the original documents. |
| Administrators | Cloud | Manage user accounts, budgets and the eval-review page. |
| Legal experts (eval reviewers) | Cloud, admin role | Rate answers on the eval rubric (human-as-judge). |

Users are expected to have completed the AI-literacy training ([ai_literacy.md](ai_literacy.md)).

## Intended use cases

1. **Document-grounded research:** asking questions about statutes, judgments, contracts, internal guidelines and commentary that the user has indexed (German and English; PDF, scanned PDF, TXT).
2. **Structured assessment of an inquiry:** the inquiry is split into legal issues, and each issue gets an analysis with verified citations (document, page, verbatim quote), a conclusion, open questions and a confidence level. The style can be `structured` (default) or `gutachtenstil`.
3. **Finding norms:** locating passages that cite specific norms (for example "§ 823 BGB", "Art. 6 DSGVO") or case numbers.
4. **Export:** saving an assessment and its source list as DOCX or PDF, with the model, prompt version and timestamp in the footer.

Every output is a **draft for a qualified person to review**. The user stays responsible for every legal conclusion.

## Explicit exclusions (not intended, not supported)

| # | Excluded use | Reason |
|---|---|---|
| X1 | **Use by a judicial authority or on its behalf** (courts, public prosecution acting judicially, alternative dispute resolution bodies) **to research or interpret facts and law, or to apply the law to a concrete set of facts.** | This is the Annex III no. 8(a) high-risk use case. Jura Bot is not designed or documented as a high-risk system. |
| X2 | **Automated decisions** of any kind. The output must not take effect without a human assessment, and must not be fed automatically into decisions about natural persons (for example on claims, benefits, employment, credit or enforcement). | Human oversight; GDPR Art. 22. |
| X3 | **A substitute for legal advice.** The answers are not binding legal advice and must not be passed to clients or third parties without professional review. | Accuracy limits of LLMs; professional-conduct rules. |
| X4 | Use by **consumers or laypeople** without professional supervision. | They cannot check the citations reliably. |
| X5 | Use with **original documents that may not be processed** for this purpose (no legal basis, confidentiality obligation without consent). | GDPR; professional secrecy (for example § 203 StGB). The deploying institution decides. |
| X6 | Questions **outside the indexed documents**, or answering from the model's general knowledge. | The system is designed to refuse ("insufficient basis") instead of answering. |
| X7 | Profiling or evaluating natural persons, for example their credibility, risk or behaviour. | Possible high-risk categories (Annex III); not designed for it. |
| X8 | Election, law-enforcement, migration or other Annex III areas. | Not assessed. |

Exclusions X1, X2 and X3 are stated in the terms of use, the README, the in-app notice ([transparency.md](transparency.md)) and the AI-literacy training.

## Operating conditions

- **Pseudonymization is mandatory and cannot be turned off.** The LLM, the vector store and the logs only ever see tokens such as `[PERSON_3]`.
- **Local mode:** single user; Ollama provides the LLM and the embeddings; data stays on the laptop.
- **Cloud mode:** several users with app-managed accounts and per-user data isolation; the LLM is reached through OpenRouter with zero data retention and data collection denied; embeddings run on the VM in an Ollama container.
- Languages: German and English. Other languages and jurisdictions are possible through plugins, but each needs its own evaluation and a review of this document.

## Foreseeable misuse and countermeasures

| Foreseeable misuse | Countermeasure |
|---|---|
| A court or judicial employee uses the cloud instance for case work (X1) | Terms of use; deploying institutions confirm that they do not use it this way; a reclassification trigger in [risk_classification.md](risk_classification.md). TODO (phase 4): decide whether an onboarding confirmation is required. |
| Copying answers unchecked into client advice (X3) | Disclaimer, citations, the "unbelegt" flag, confidence level, training. |
| Asking about matters with no indexed basis (X6) | Sufficiency check with refusal. |
| Uploading data without a legal basis (X5) | Upload notice; the institution's DPIA ([../governance/dpia.md](../governance/dpia.md)). |

## Sign-off

| Role | Name | Date | Decision |
|---|---|---|---|
| Maintainer | TODO | TODO | TODO |
| Legal review | TODO | TODO | TODO |
