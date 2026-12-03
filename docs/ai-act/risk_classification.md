# Risk classification (EU AI Act)

> **Requires legal review.** This document provides structure, not legal advice. Status of AI Act harmonised standards/timelines last checked: 2026-12-02.

**Result under the stated intended purpose:** Jura Bot is **not a high-risk AI system**. It is an AI system with **transparency obligations (Art. 50)** — "limited risk" — plus the general AI-literacy duty (Art. 4).
This result is only valid as long as the intended purpose in [intended_purpose.md](intended_purpose.md), and in particular exclusion X1, is respected.

## 1. Is it an AI system? (Art. 3(1))

Yes. It infers outputs (assessments, analysis, citations) from inputs, using LLMs, embeddings, a cross-encoder and NER models.

## 2. Roles

| Actor | Likely role | Note |
|---|---|---|
| Jura Bot maintainers (open-source project) | Provider of the AI system when it is placed on the market or put into service under the project name | Released under EUPL-1.2. The open-source exemption (Art. 2(12)) does **not** cover Art. 50 or high-risk systems. TODO legal review: does a free PyPI release count as "placing on the market"? |
| Deploying institution | Deployer (Art. 3(4)); becomes a provider if it rebrands or substantially modifies the system (Art. 25) | Branding is configurable, so this has to be checked for each deployment. |
| Model providers (Ollama models, OpenRouter models) | Providers of general-purpose AI models | Jura Bot integrates GPAI models and is not itself a GPAI model provider. |

## 3. Prohibited practices (Art. 5)

None apply. There is no manipulation, social scoring, biometric categorisation, emotion recognition or prediction of criminal offences.

## 4. High risk under Art. 6(1) (safety component / Annex I)

Not applicable. Jura Bot is not a safety component of a product covered by Annex I legislation.

## 5. High risk under Art. 6(2) and Annex III

Relevant entry, **Annex III no. 8(a)**: AI systems intended to be used by a judicial authority, or on its behalf, to assist it in researching and interpreting facts and the law and in applying the law to a concrete set of facts, or to be used in a similar way in alternative dispute resolution.

| Question | Answer under the intended purpose |
|---|---|
| Is it intended to be used by a judicial authority or on its behalf? | **No.** It is excluded (X1). The intended users are legal professionals who are not acting as or for a judicial authority. |
| Is it used in alternative dispute resolution in a similar way? | **No.** Excluded (X1). |
| Other Annex III areas (employment, essential services, law enforcement, migration, democratic processes)? | **No.** Excluded (X7, X8). |
| Does it profile natural persons (Art. 6(3) last subparagraph)? | **No.** Pseudonymized documents are processed for research; persons are not evaluated. |

**Conclusion:** the system does not fall under Annex III, so Art. 6(2) does not apply.

**Precaution (Art. 6(3) and 6(4)):** if a reviewer considers Annex III no. 8 to apply anyway, the fallback argument is Art. 6(3): the system performs a preparatory task and does not materially influence the outcome of decisions, because there is a human in the loop, citations are verified, and there are no automated decisions. Under Art. 6(4) such an assessment must be documented **before** placing on the market, and the system registered (Art. 49(2)). TODO (legal review): decide whether to document this fallback formally.

## 6. Transparency obligations (Art. 50) — apply

- **Art. 50(1):** users must be informed that they are interacting with an AI system. Implemented through the notices in [transparency.md](transparency.md).
- **Art. 50(2):** machine-readable marking of AI-generated text. TODO (legal review, phase 6): check whether it applies to text that is then reviewed by a professional and whether an exception applies. Planned anyway: export metadata (model, prompt version, timestamp) and an "AI-generated" label in the UI and the exports.
- **Art. 50(4):** this concerns deployers publishing text on matters of public interest. Not intended; noted in the training.

## 7. Other obligations that apply regardless

- **Art. 4 AI literacy:** [ai_literacy.md](ai_literacy.md).
- **GDPR:** [../governance/dpia.md](../governance/dpia.md).
- Voluntary: Annex IV-style technical documentation ([technical_documentation.md](technical_documentation.md)), risk register, eval reports.

## 8. Triggers for reclassification

Repeat this assessment (and note it in the CHANGELOG and an ADR) when any of the following happens:

| # | Trigger |
|---|---|
| T1 | A court, public prosecutor acting judicially, judicial service or ADR body wants to use the system, or an institution deploys it on their behalf. |
| T2 | The intended purpose or the intended users change (for example consumers, public authorities deciding on benefits). |
| T3 | Outputs are fed automatically into decisions, or the human-review step is removed. |
| T4 | New functions that evaluate or profile persons (for example credibility, risk scores). |
| T5 | Use in another Annex III area (employment, education, essential services, migration, law enforcement). |
| T6 | A deploying institution rebrands or substantially modifies the system (Art. 25). |
| T7 | The Commission amends Annex III (Art. 7), publishes guidelines on Art. 6, or the timelines change (for example through the "Digital Omnibus" proposals). TODO: re-check the status at every minor release. |
| T8 | A new jurisdiction or language plugin is shipped as part of the project. |

## 9. Obligations if the system were high risk

If a trigger leads to high-risk classification, at least the following would apply before go-live in that context. Each needs its own work package.

| Obligation | Article | Current state in Jura Bot |
|---|---|---|
| Risk management system | Art. 9 | Risk register exists; would need a formal, lifecycle-wide process |
| Data and data governance | Art. 10 | Datasheets planned; bias assessment missing |
| Technical documentation (Annex IV) | Art. 11 | Voluntary structure exists; would become mandatory and complete |
| Record-keeping (automatic logs) | Art. 12 | Metadata audit log planned; retention and log contents would need review |
| Transparency and instructions for use for deployers | Art. 13 | README / user guide; would need formal instructions for use |
| Human oversight | Art. 14 | Citations, disclaimer, refusal, no automated decisions; would need documented oversight measures and training for the overseeing persons |
| Accuracy, robustness, cybersecurity | Art. 15 | Eval suite, security tests, pentest; declared accuracy levels would be needed |
| Quality management system | Art. 17 | Not in place |
| Conformity assessment, EU declaration, CE marking | Art. 43, 47, 48 | Not in place |
| Registration in the EU database | Art. 49 | Not in place |
| Post-market monitoring, serious-incident reporting | Art. 72, 73 | [../ai/monitoring.md](../ai/monitoring.md) and the incident log would need a formal plan |
| Deployer duties (incl. fundamental rights impact assessment for public bodies) | Art. 26, 27 | Up to the deploying institution |

## 10. Timeline note

As of 2026-12-02 (to be verified at each review): prohibited practices and AI literacy have applied since 2 February 2025; GPAI obligations since 2 August 2025; Art. 50 and Annex III obligations were scheduled for 2 August 2026, and the Commission has proposed postponing the high-risk obligations. TODO (legal review): confirm the dates in force and the status of the harmonised standards.

## Sign-off

| Role | Name | Date | Result |
|---|---|---|---|
| Maintainer | TODO | TODO | TODO |
| Legal review | TODO | TODO | TODO |
