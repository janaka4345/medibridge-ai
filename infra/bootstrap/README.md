# MediBridge AI — AWS `dev` Bootstrap Inventory

Manual Free-Tier AWS `dev` environment provisioned in **`ap-southeast-2` (Sydney)** (isolated via `medibridge-dev-*` naming and `Project=medibridge-dev` tags). No secrets or concrete AWS resource IDs are recorded in this file.

## 1. Billing Guardrails (Existing Account Budgets)

- `My Monthly Cost Budget`: **\$5.00 USD / month** (`COST`)
- `My Zero-Spend Budget`: **\$1.00 USD / month** (`COST`)

## 2. Networking & Security Groups

- **VPC**: `<vpc-id>` (default VPC, `ap-southeast-2`)
- **EC2 Security Group**: `medibridge-dev-ec2-sg` (`<ec2-sg-id>`) — inbound TCP `80`, `443` from `0.0.0.0/0` (zero SSH port `22`).
- **RDS Security Group**: `medibridge-dev-rds-sg` (`<rds-sg-id>`) — inbound TCP `5432` from `medibridge-dev-ec2-sg` only.

## 3. Database (Free-Tier RDS PostgreSQL 18)

- **Identifier**: `medibridge-dev-db`
- **Endpoint**: `<rds-endpoint>:5432` (stored in SSM `/medibridge/dev/DATABASE_URL`)
- **Engine / Class**: PostgreSQL `18.7`, `db.t4g.micro`, Single-AZ, `20 GB gp3`, `--no-publicly-accessible`
- **Database**: `medibridge`
- **Extensions**: `postgis`, `pg_trgm`, `vector`
- **Roles**:
  - `app_user`: full privileges on `medibridge`, `public`, and `ingestion`
  - `crawler_writer`: `USAGE` on `ingestion` + `SELECT, INSERT, UPDATE` on tables in `ingestion` (zero access to `public`/`catalog`)

## 4. Compute (Free-Tier EC2 + SSM, Zero SSH)

- **Instance ID**: `<ec2-instance-id>` (stored in GitHub Environment `dev` variable `EC2_INSTANCE_ID`)
- **Public IPv4**: `<ec2-public-ipv4>`
- **Instance Type / AMI**: `t3.micro` (x86_64), Ubuntu 24.04 LTS (`ami-02c7ddeb07637b5bf`), `30 GB gp3` EBS
- **Host Config**: 2 GB `/swapfile`, Docker Engine `29.10.1` + Compose plugin, `postgresql-client`, `/opt/medibridge`, `/run/medibridge`
- **IAM Instance Profile**: `medibridge-dev-ec2-profile` → `medibridge-dev-ec2-role` (`AmazonSSMManagedInstanceCore` + read-only `ssm:GetParameter*` on `/medibridge/dev/*`)

## 5. SSM Parameter Store (`/medibridge/dev/*`, Standard Tier)

- `DATABASE_URL` (`SecureString`, `app_user`)
- `CRAWLER_DATABASE_URL` (`SecureString`, `crawler_writer`)
- `RDS_MASTER_PASSWORD` (`SecureString`, `postgres`)
- `OPENAI_API_KEY` (`SecureString`)
- `CLERK_PUBLISHABLE_KEY` (`SecureString`)
- `CLERK_SECRET_KEY` (`SecureString`)
- `CLERK_JWKS_URL` (`SecureString`)
- `CLERK_WEBHOOK_SECRET` (`SecureString` — placeholder until Clerk webhook is registered)
- `GUEST_COOKIE_SIGNING_KEY` (`SecureString`, generated 48-char random)
- `INTERNAL_API_TOKEN` (`SecureString`, generated 48-char random — shared between `api` and `crawler` for internal reconcile callbacks; required before `deploy-dev` outside `local`/`test`)
- `LANGSMITH_API_KEY` (`SecureString` — placeholder)
- `APP_ENV` (`String` = `dev`)
- `DEV_ALLOW_DRAFT` (`String` = `true`)

## 6. GitHub OIDC & Environment `dev`

- **OIDC Provider**: `arn:aws:iam::<aws-account-id>:oidc-provider/token.actions.githubusercontent.com`
- **Deploy Role**: `arn:aws:iam::<aws-account-id>:role/medibridge-dev-github-deploy` (trusts `repo:janaka4345/medibridge-ai:ref:refs/heads/main`; `ssm:SendCommand` scoped to the `dev` EC2 instance and `AWS-RunShellScript`)
- **GitHub Environment `dev` variables**:
  - `AWS_REGION` = `ap-southeast-2`
  - `AWS_DEPLOY_ROLE_ARN` = `arn:aws:iam::<aws-account-id>:role/medibridge-dev-github-deploy`
  - `EC2_INSTANCE_ID` = `<ec2-instance-id>`
  - `DEV_BASE_URL` = `https://dev.medibridge-ai.orynlabs.site`

## 7. Manual DNS & Clerk Webhook Steps

1. **Namecheap DNS (`orynlabs.site`)**:
   - Domain List → `orynlabs.site` → **Manage** → **Advanced DNS**
   - Add **A Record**: Host = `dev.medibridge-ai`, Value = `<ec2-public-ipv4>`, TTL = `Automatic` (or `5 min`)
2. **Clerk Webhook (after first deploy)**:
   - Clerk Dashboard → **Webhooks** → **Add Endpoint**
   - Endpoint URL: `https://dev.medibridge-ai.orynlabs.site/api/v1/webhooks/clerk`
   - Subscribe to: `user.deleted` (and `user.updated` if needed)
   - Copy the Signing Secret (`whsec_...`) and update SSM `/medibridge/dev/CLERK_WEBHOOK_SECRET`:
     ```bash
     aws ssm put-parameter --region ap-southeast-2 --name "/medibridge/dev/CLERK_WEBHOOK_SECRET" --type SecureString --value "whsec_..." --overwrite
     ```

## 8. `@sha256:` Rollback Procedure

All `dev` deployments pin exact immutable `@sha256:` digests published to GHCR and verified via keyless Sigstore build provenance (`gh attestation verify`). To roll back `https://dev.medibridge-ai.orynlabs.site` to a previously verified release:

1. **Identify the target immutable `@sha256:` digests** from the prior green `publish` job summary on `main` (or inspect the currently deployed digests via `deployed-dev` tags):
   ```bash
   gh run list --workflow ci.yml --branch main --status success --limit 10
   # Or inspect the current deployed-dev manifest digests:
   docker buildx imagetools inspect ghcr.io/janaka4345/medibridge-ai/api:deployed-dev
   docker buildx imagetools inspect ghcr.io/janaka4345/medibridge-ai/web:deployed-dev
   docker buildx imagetools inspect ghcr.io/janaka4345/medibridge-ai/crawler:deployed-dev
   ```
2. **Dispatch `CI/CD` (`workflow_dispatch`) on `main`** with the three immutable `@sha256:` digest references:
   ```bash
   gh workflow run ci.yml --ref main \
     -f api_image="ghcr.io/janaka4345/medibridge-ai/api@sha256:<digest>" \
     -f web_image="ghcr.io/janaka4345/medibridge-ai/web@sha256:<digest>" \
     -f crawler_image="ghcr.io/janaka4345/medibridge-ai/crawler@sha256:<digest>"
   ```
3. **What `deploy-dev` verifies automatically during rollback**:
   - Rejects any non-digest (`@sha256:`) reference.
   - Re-verifies Sigstore build provenance attestations (`gh attestation verify`) against `.github/workflows/ci.yml` on `refs/heads/main`.
   - Materializes `/medibridge/dev/*` SSM parameters to `/run/medibridge/dev.env` (`tmpfs`, `0600`), pulls the target digests, runs idempotent migrations/seeds, and swaps Compose services with readiness waits.
   - Runs Playwright `@smoke` against `https://dev.medibridge-ai.orynlabs.site` (verifying `/api/config` `200`, private `/healthz` and `/readyz` `404`, and zero console/page errors).
   - Moves the `:deployed-dev` tag onto the rolled-back digests only after `@smoke` passes.
4. **Database migration caveat**: Alembic migrations are forward-only; if a rollback crosses a destructive schema migration, restore RDS `medibridge-dev-db` from its automated snapshot before dispatching the older digests.
