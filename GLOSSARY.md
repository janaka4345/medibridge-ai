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
