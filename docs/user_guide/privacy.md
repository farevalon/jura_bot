---
status: draft
---

# Privacy

jura_bot is built for confidential legal work. Protecting personal data is **always on**; it cannot be switched off.

## Names are replaced before the AI reads anything

When you add a document or ask a question, jura_bot first finds personal details and replaces them with **placeholders**:

> *Herr Müller verklagte die Bäckerei Schmidt GmbH in Köln.*
>
> becomes
>
> *Herr [PERSON_1] verklagte die [ORGANISATION_1] in [PLACE_1].*

This covers names of people and organisations, addresses, places, phone numbers, e-mail addresses, bank account numbers (IBAN), tax and social-security numbers, case numbers and dates of birth.

- The **same person always gets the same placeholder**, so the AI can still follow who did what.
- **Legal references stay as they are:** courts, authorities and rules such as *§ 823 BGB* or *BGH* are not personal data.
- **The real names come back only on your screen.** The list that links placeholders to real names is encrypted and belongs to you alone.

## Where your data stays

=== "Laptop"

    Everything — documents, answers, the list of names — stays **on your computer**. Nothing is sent to the internet.

=== "Server"

    Documents and the encrypted list of names stay **on your organisation's server**, separated per user. For writing the answer, only text **with placeholders** is sent to an AI service, which is bound by contract not to keep or reuse it.

## No detection is perfect

Very rare names, unusual spellings or poorly scanned pages can occasionally be missed. jura_bot is tested regularly against this, and the results are published (see *Models, prompts and evaluation*). If you notice a name that was not replaced, tell your administrator.

## Deleting your data

Deleting a document removes it from future answers. Deleting your account (server) or your data (laptop) also makes your list of names permanently unreadable, including in backups.

More detail for data-protection officers: [data protection impact assessment](../governance/dpia.md).
