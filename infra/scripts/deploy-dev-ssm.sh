#!/usr/bin/env bash
set -euo pipefail

: "${AWS_REGION:?AWS_REGION is required}"
: "${EC2_INSTANCE_ID:?EC2_INSTANCE_ID is required}"
: "${API_IMAGE:?API_IMAGE digest reference is required}"
: "${WEB_IMAGE:?WEB_IMAGE digest reference is required}"
: "${CRAWLER_IMAGE:?CRAWLER_IMAGE digest reference is required}"
if [ -z "${DEV_DOMAIN:-}" ] && [ -n "${DEV_BASE_URL:-}" ]; then
  DEV_DOMAIN="${DEV_BASE_URL#http://}"
  DEV_DOMAIN="${DEV_DOMAIN#https://}"
  DEV_DOMAIN="${DEV_DOMAIN%%/*}"
fi
DEV_DOMAIN="${DEV_DOMAIN:?DEV_DOMAIN or DEV_BASE_URL is required}"

# Base64-encode deployment manifests from the exact checked-out commit so EC2
# always matches the commit being deployed with zero manual file drift.
COMPOSE_YML_B64="$(base64 -w0 compose.yml)"
COMPOSE_PUBLISHED_B64="$(base64 -w0 compose.published.yaml)"
COMPOSE_DEV_B64="$(base64 -w0 compose.dev.yaml)"
CADDYFILE_B64="$(base64 -w0 infra/docker/caddy/Caddyfile)"

REMOTE_SCRIPT="$(cat <<EOF
set -eu

mkdir -p /opt/medibridge/infra/docker/caddy
mkdir -p /run/medibridge
chmod 700 /run/medibridge

printf '%s' '${COMPOSE_YML_B64}' | base64 -d > /opt/medibridge/compose.yml
printf '%s' '${COMPOSE_PUBLISHED_B64}' | base64 -d > /opt/medibridge/compose.published.yaml
printf '%s' '${COMPOSE_DEV_B64}' | base64 -d > /opt/medibridge/compose.dev.yaml
printf '%s' '${CADDYFILE_B64}' | base64 -d > /opt/medibridge/infra/docker/caddy/Caddyfile

# Materialize /medibridge/dev/* SSM SecureString parameters into tmpfs (/run/medibridge/dev.env)
python3 - <<'PY'
import os
import boto3

ssm = boto3.client("ssm", region_name="${AWS_REGION}")
paginator = ssm.get_paginator("get_parameters_by_path")
params = []
for page in paginator.paginate(Path="/medibridge/dev", Recursive=True, WithDecryption=True):
    params.extend(page.get("Parameters", []))

params.sort(key=lambda p: p["Name"])
tmp_path = "/run/medibridge/dev.env.tmp"
final_path = "/run/medibridge/dev.env"
fd = os.open(tmp_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
with os.fdopen(fd, "w", encoding="utf-8") as fh:
    for param in params:
        key = param["Name"].rsplit("/", 1)[-1]
        val = str(param["Value"]).replace("\r", "").replace("\n", "")
        fh.write(f"{key}={val}\n")
os.replace(tmp_path, final_path)
print(f"Materialized {len(params)} SSM parameters to {final_path}")
PY

cd /opt/medibridge
export COMPOSE_FILE="compose.yml:compose.published.yaml:compose.dev.yaml"
export API_IMAGE='${API_IMAGE}'
export WEB_IMAGE='${WEB_IMAGE}'
export CRAWLER_IMAGE='${CRAWLER_IMAGE}'
export DEV_DOMAIN='${DEV_DOMAIN}'
export MEDIBRIDGE_DEV_ENV_FILE="/run/medibridge/dev.env"

docker compose pull api web crawler edge redis

# Pre-swap database migration, canonical specialty seed, and dev clinical ruleset seed
docker compose run --rm --no-deps api alembic upgrade head
docker compose run --rm --no-deps api python -m app.cli.seed_catalog_specialties
docker compose run --rm --no-deps api python -m app.cli.seed_clinical_ruleset

# Swap services cleanly with readiness wait; surface container logs on failure
if ! docker compose up -d --no-build --remove-orphans --wait --wait-timeout 180; then
  echo "=== docker compose ps ===" >&2
  docker compose ps -a >&2 || true
  echo "=== docker compose logs (api, crawler) ===" >&2
  docker compose logs --tail=60 --no-color api crawler >&2 || true
  exit 1
fi

# Reload Caddy so bind-mounted Caddyfile updates take effect immediately without downtime
docker compose exec -T edge caddy reload --config /etc/caddy/Caddyfile

# Reclaim space from replaced images on the 30 GB EBS volume
docker image prune -f >/dev/null 2>&1 || true

docker compose ps
EOF
)"

PARAMETERS_JSON="$(python3 -c '
import json, sys
print(json.dumps({"commands": [sys.stdin.read()]}))
' <<< "${REMOTE_SCRIPT}")"

COMMAND_ID="$(aws ssm send-command \
  --region "${AWS_REGION}" \
  --instance-ids "${EC2_INSTANCE_ID}" \
  --document-name "AWS-RunShellScript" \
  --comment "MediBridge AI dev deploy" \
  --timeout-seconds 600 \
  --parameters "${PARAMETERS_JSON}" \
  --query "Command.CommandId" \
  --output text)"

echo "SSM Command ID: ${COMMAND_ID}"

STATUS="Pending"
for _ in $(seq 1 90); do
  sleep 5
  STATUS="$(aws ssm get-command-invocation \
    --region "${AWS_REGION}" \
    --command-id "${COMMAND_ID}" \
    --instance-id "${EC2_INSTANCE_ID}" \
    --query "Status" \
    --output text 2>/dev/null || echo "Pending")"

  case "${STATUS}" in
    Pending|InProgress|Delayed)
      echo "SSM status: ${STATUS}..."
      ;;
    Success|Failed|TimedOut|Cancelled|Cancelling)
      break
      ;;
    *)
      echo "SSM status: ${STATUS}..."
      ;;
  esac
done

INVOCATION_JSON="$(aws ssm get-command-invocation \
  --region "${AWS_REGION}" \
  --command-id "${COMMAND_ID}" \
  --instance-id "${EC2_INSTANCE_ID}" \
  --output json || echo '{}')"

python3 -c '
import json, sys
data = json.load(sys.stdin)
print("=== SSM Standard Output ===")
print(data.get("StandardOutputContent", ""))
print("=== SSM Standard Error ===")
print(data.get("StandardErrorContent", ""))
' <<< "${INVOCATION_JSON}"

if [ "${STATUS}" != "Success" ]; then
  echo "SSM deploy command failed with status: ${STATUS}" >&2
  exit 1
fi
