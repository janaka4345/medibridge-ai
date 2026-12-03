# MediBridge AI

Conversational doctor discovery, channeling information, and catalog governance platform for Sri Lanka.

## Language

### Core Discovery

**Doctor Discovery**:
The end-to-end journey of helping a **Patient** move from an ordinary-language health concern to a transparent, sourced shortlist of relevant doctors and **Published Schedules**.
_Avoid_: Diagnosis, symptom checker, medical advice

**Specialty Navigation**:
A non-diagnostic suggestion of one or more medical specialties based on **Patient**-reported context and clinician-reviewed mappings, always showing uncertainty and a general physician fallback.
_Avoid_: Triage diagnosis, clinical recommendation

**Published Schedule**:
A channeling day/time/hospital entry observed from an approved source, carrying provenance and freshness metadata — never a guarantee of live slot availability.
_Avoid_: Live slot, bookable appointment, real-time availability

**Verified Profile**:
A doctor profile whose specified identity and Sri Lanka Medical Council (SLMC) registration fields have been checked through an approved method and timestamped, distinguishing general registration from specialist registration.
_Avoid_: Scraped profile, auto-verified doctor

### Roles

**Patient**:
A person using **MediBridge AI** to describe a health concern, explore **Specialty Navigation** results, and find doctors and **Published Schedules**.
_Avoid_: User (when Patient is meant), customer, client

**Catalog Administrator**:
A staff operator who manages doctor, hospital, specialty, and source records, triggers ingestion runs, and reviews staged catalog changes before publication.
_Avoid_: Superuser, editor, clinical reviewer

**Clinical Reviewer**:
A qualified Sri Lankan medical practitioner who reviews and approves symptom-to-specialty mappings, deterministic red-flag safety rules, and clinical evaluation cases.
_Avoid_: Admin, catalog operator

**Platform Operator**:
An engineering or operations staff member who monitors deployments, infrastructure health, CI/CD, and security incidents without routine access to clinical or patient content.
_Avoid_: Admin, developer

### Access & Consent

**Guest Session**:
An unauthenticated, short-lived **Doctor Discovery** session persisted server-side with a 24-hour TTL (purged automatically on expiry), bound to a signed HTTP-only session cookie, a session-scoped **Consent Record**, and guest usage limits, with optional ownership transfer upon signing in.
_Avoid_: Anonymous user, temporary account, guest thread

**Consent Record**:
A versioned, timestamped acknowledgement by a **Patient** (or within a **Guest Session**) of **MediBridge AI**'s non-diagnostic disclaimer and health-context processing notice.
_Avoid_: Terms checkbox, disclaimer banner

### Safety & Clinical Governance

**Safety Gate**:
A deterministic, non-LLM check that evaluates **Patient** messages and **Structured Intake** against clinician-governed red-flag rules and fails closed on emergencies (`1990` Suwa Seriya / nearest ETU).
_Avoid_: AI triage, LLM safety filter, symptom screener

**Clinical Ruleset**:
An immutable, versioned bundle of red-flag safety rules, symptom-to-specialty mappings, and clinical escalation copy governed by a **Clinical Reviewer**.
_Avoid_: Prompt config, safety YAML, doctor rules

**Structured Intake**:
The normalized summary of a **Patient**'s reported symptoms, duration/onset, age band, and search preferences shown in an inline editable card alongside **Specialty Navigation**.
_Avoid_: Medical history, patient chart, intake form

### Catalog & Ingestion

**Data Source**:
An approved external hospital website, directory, or partner feed registered in `ingestion` with explicit legal clearance and crawl configuration.
_Avoid_: Scraper target, website config, feed URL

**Crawl Run**:
A single queued or executed ingestion job for one **Data Source**, tracked from dispatch through completion with item counts and error telemetry.
_Avoid_: Scrape task, spider job, sync run

**Staged Change**:
A normalized doctor, hospital, affiliation, or **Published Schedule** record emitted by a **Crawl Run** with computed diffs and duplicate candidates awaiting **Catalog Administrator** review.
_Avoid_: Pending doctor, draft profile, raw scrape item
