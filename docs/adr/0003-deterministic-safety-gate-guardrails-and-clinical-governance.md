# Deterministic dual-pass safety gate, grounded LLM guardrails, and safety-owned clinical governance

MediBridge AI enforces clinical safety in the `safety` module through a deterministic, non-LLM **Safety Gate** that runs at two checkpoints — a fast pre-LLM lexical screen (with simple negation-window awareness) on raw **Patient** messages and a structured predicate evaluator on **Structured Intake** — short-circuiting emergencies to clinician-authored Sri Lanka emergency copy (`1990` Suwa Seriya / nearest ETU) and failing closed whenever no active **Clinical Ruleset** is loaded or evaluation errors occur. All LLM outputs are strictly grounded by PostgreSQL `doctor_id`/`schedule_id` hydration plus a deterministic prose policy scanner (with at most one bounded retry before a safe fallback), while `safety` owns all **Clinical Reviewer**-governed artifacts (versioned red-flag rules, symptom-to-specialty mappings, escalation copy, and an append-only clinical audit log) and a centralized PII/health-text redaction boundary.

## Considered Options

- **LLM-only safety classification or prompt-only guardrails**: Rejected because probabilistic models can be prompt-injected or misclassify emergencies; clinical red flags must be deterministic, auditable, and un-overridable by an LLM.
- **Store symptom-to-specialty mappings inside `catalog` instead of `safety`**: Rejected because it mixes **Catalog Administrator** data with **Clinical Reviewer** governance and would duplicate versioning, `approved_by != created_by` sign-off, and clinical audit logging across two modules.
- **Block every initial turn for mandatory intake confirmation before searching**: Rejected because forcing an extra click on clear inputs adds friction; instead, the assistant asks bounded (1–2 turn) non-diagnostic clarifying questions in chat when relevant details are missing, then auto-proceeds with an inline editable **Structured Intake** card (always re-running Pass 2 of the **Safety Gate** on every reply or card edit).
- **Allow unapproved draft clinical rules in any environment**: Rejected because unreviewed clinical logic must never reach `staging` or `prod`; `CLINICAL_GOVERNANCE_MODE=dev_allow_draft` is restricted strictly to `local`/`dev` with startup fail-closed enforcement and a mandatory unreviewed-rules watermark.

## Consequences

- Red-flag rules use a strictly typed JSON predicate DSL (`all_of` / `any_of` / `not` + explicit normalized phrase matchers, zero `eval()`, zero arbitrary user-authored regex) producing three deterministic outcomes: `emergency` (hard stop), `urgent_same_day` (warning banner + optional continue), and `routine`.
- `safety` references canonical `specialty_id`s from `catalog` via `catalog/interface.py` while keeping `catalog` purely focused on doctors, hospitals, **Published Schedules**, and the master specialty list.
- All **Patient** text and scraped catalog text are isolated in untrusted XML-delimited blocks; direct PII (Sri Lankan NIC, phone, email, address) is stripped across logs, errors, and future trace hooks, and raw symptom text is excluded from standard application logs by default.
- After an `emergency` hard stop, a **Patient** may still submit a clarifying follow-up message, which re-runs both **Safety Gate** passes from scratch with zero ability for an LLM to override a matching red flag.
