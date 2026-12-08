# Database Seeding Guide

This guide covers seeding MediBridge AI with a full test dataset locally and against the private AWS `dev` RDS PostgreSQL instance from your laptop.

## What Gets Seeded

Running `python -m app.cli.seed_full` idempotently populates:

- **Canonical Specialties & Aliases**: All 19 canonical specialties and starter aliases.
- **Hospitals**: 8 Sri Lankan hospitals across Colombo, Kandy, Galle, and Negombo with PostGIS coordinates.
- **Doctors & Schedules**: 95 doctors (**5 primary doctors per specialty** across all 19 specialties) with varied SLMC verification statuses (`specialist_verified`, `general_verified`, `unverified_sourced`), multi-hospital affiliations, published schedules, LKR fees, and freshness ages.
- **Clinical Ruleset**: `ruleset_v0_1_0_dev.json` (only when no active approved ruleset exists).
- **Ingestion Data Sources**: The 4 v1 hospital `DataSource` records (`durdans`, `ninewells`, `asiri`, and `nawaloka` as `pending_review`).

> [!NOTE]
> `seed_full` uses deterministic `medibridge.full_seed.*` UUIDs and `SLMC-FULL-*` numbers, so it is safe to re-run and does not collide with `app.cli.seed_e2e` (which remains restricted to `local` and `test` E2E runs).

### Environment Guard

`app.cli.seed_full` is restricted to `APP_ENV` in `{"local", "test", "dev"}` and fails closed in `staging` and `production`.

---

## Option 1: Seed Local Postgres

Ensure your local Postgres + PostGIS container is running, then run from `apps/api`:

```powershell
cd "apps/api"
uv run alembic upgrade head
uv run python -m app.cli.seed_full
```

---

## Option 2: Seed AWS Dev RDS from Your Laptop

The `dev` RDS instance (`medibridge-dev-db`) is private (`--no-publicly-accessible`) and only accepts port `5432` traffic from the `dev` EC2 security group. The manual scripts open an AWS SSM port-forwarding tunnel through the `dev` EC2 instance in `ap-southeast-2` (the RDS hostname is automatically derived from `/medibridge/dev/DATABASE_URL` in SSM unless overridden via `-RdsHost` / `RDS_HOST`).

### Prerequisites

- **AWS CLI v2** (`aws`) with an active session (`aws login` or configured IAM credentials)
- **AWS Session Manager Plugin** (`session-manager-plugin`)
- **`uv`** installed locally (for PowerShell/Bash tunnel mode)

### Windows (PowerShell)

1. Authenticate with AWS if your session has expired:

   ```powershell
   aws login
   ```

2. Run the seed script from the repo root (passing your `dev` EC2 instance ID via `-InstanceId` or `$env:EC2_INSTANCE_ID`):

   ```powershell
   $env:EC2_INSTANCE_ID = "<dev-ec2-instance-id>"
   .\infra\scripts\seed-dev-rds.ps1
   ```

#### Useful Flags

- **Skip Alembic migrations** (if the schema is already at `head`):

  ```powershell
  .\infra\scripts\seed-dev-rds.ps1 -SkipMigrate
  ```

- **Use a different local tunnel port** (if `15432` is busy):

  ```powershell
  .\infra\scripts\seed-dev-rds.ps1 -LocalPort 15433
  ```

- **Run inside the deployed EC2 `api` container** (via `aws ssm send-command`, requires `seed_full.py` to already be in the deployed `:deployed-dev` image):

  ```powershell
  .\infra\scripts\seed-dev-rds.ps1 -ViaEc2
  ```

### Bash / WSL / macOS / Linux

```bash
aws login
EC2_INSTANCE_ID="<dev-ec2-instance-id>" ./infra/scripts/seed-dev-rds.sh
```

Set `SKIP_MIGRATE=1` to skip `alembic upgrade head`, or `LOCAL_PORT=15433` to change the local tunnel port:

```bash
EC2_INSTANCE_ID="<dev-ec2-instance-id>" SKIP_MIGRATE=1 LOCAL_PORT=15433 ./infra/scripts/seed-dev-rds.sh
```

---

## Troubleshooting

- **`Your session has expired. Please reauthenticate using 'aws login'.`**
  Run `aws login` in your terminal and re-run the script.
- **`Required command 'session-manager-plugin' was not found.`**
  Install the AWS Session Manager plugin and ensure it is on your `PATH`.
- **Port `15432` already in use / tunnel timeout**
  Pass `-LocalPort 15433` (PowerShell) or `LOCAL_PORT=15433` (Bash).
- **RDS still shows fewer records than expected**
  Confirm the script printed `Seeded full database: {... 'doctors_total': 95 ...}` and exited with code `0`. Re-running the script is idempotent and safe.
