#!/usr/bin/env bash
set -euo pipefail

# Manually seed the AWS dev RDS database from a laptop via AWS SSM port forwarding.
# Usage:
#   EC2_INSTANCE_ID=i-... ./infra/scripts/seed-dev-rds.sh
#   EC2_INSTANCE_ID=i-... SKIP_MIGRATE=1 ./infra/scripts/seed-dev-rds.sh

AWS_REGION="${AWS_REGION:-ap-southeast-2}"
: "${EC2_INSTANCE_ID:?EC2_INSTANCE_ID is required}"
RDS_HOST="${RDS_HOST:-}"
RDS_PORT="${RDS_PORT:-5432}"
LOCAL_PORT="${LOCAL_PORT:-15432}"
SKIP_MIGRATE="${SKIP_MIGRATE:-0}"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"
API_DIR="${REPO_ROOT}/apps/api"

if ! aws sts get-caller-identity --region "${AWS_REGION}" --output json >/dev/null 2>&1; then
  echo "ERROR: AWS session is not active or has expired. Run 'aws login' and retry." >&2
  exit 1
fi

RAW_DB_URL="$(aws ssm get-parameter \
  --region "${AWS_REGION}" \
  --name "/medibridge/dev/DATABASE_URL" \
  --with-decryption \
  --query "Parameter.Value" \
  --output text)"

DEV_ALLOW_DRAFT_VAL="$(aws ssm get-parameter \
  --region "${AWS_REGION}" \
  --name "/medibridge/dev/DEV_ALLOW_DRAFT" \
  --with-decryption \
  --query "Parameter.Value" \
  --output text 2>/dev/null || echo "true")"

if [ -z "${RDS_HOST}" ]; then
  RDS_HOST="$(python3 -c 'import sys; from urllib.parse import urlsplit; print(urlsplit(sys.argv[1]).hostname or "")' "${RAW_DB_URL}")"
  if [ -z "${RDS_HOST}" ]; then
    echo "ERROR: Could not derive RDS_HOST from /medibridge/dev/DATABASE_URL. Set RDS_HOST explicitly." >&2
    exit 1
  fi
fi

echo "Starting SSM port-forwarding tunnel (127.0.0.1:${LOCAL_PORT} -> ${RDS_HOST}:${RDS_PORT})..."
aws ssm start-session \
  --region "${AWS_REGION}" \
  --target "${EC2_INSTANCE_ID}" \
  --document-name "AWS-StartPortForwardingSessionToRemoteHost" \
  --parameters "host=${RDS_HOST},portNumber=${RDS_PORT},localPortNumber=${LOCAL_PORT}" \
  >/dev/null 2>&1 &
TUNNEL_PID=$!

cleanup() {
  if kill -0 "${TUNNEL_PID}" >/dev/null 2>&1; then
    echo "Closing SSM port-forwarding tunnel..."
    kill "${TUNNEL_PID}" >/dev/null 2>&1 || true
  fi
}
trap cleanup EXIT

for _ in $(seq 1 30); do
  if ! kill -0 "${TUNNEL_PID}" >/dev/null 2>&1; then
    echo "ERROR: SSM tunnel exited prematurely." >&2
    exit 1
  fi
  if python3 -c "import socket; s = socket.create_connection(('127.0.0.1', ${LOCAL_PORT}), timeout=0.5); s.close()" 2>/dev/null; then
    break
  fi
  sleep 0.5
done

TUNNELED_DB_URL="$(python3 -c '
import sys
from urllib.parse import urlsplit, urlunsplit
parts = urlsplit(sys.argv[1])
userinfo = ""
if parts.username is not None:
    userinfo = parts.username
    if parts.password is not None:
        userinfo += f":{parts.password}"
    userinfo += "@"
netloc = f"{userinfo}127.0.0.1:{sys.argv[2]}"
print(urlunsplit((parts.scheme, netloc, parts.path, parts.query, parts.fragment)))
' "${RAW_DB_URL}" "${LOCAL_PORT}")"

export APP_ENV="dev"
export DATABASE_URL="${TUNNELED_DB_URL}"
export DEV_ALLOW_DRAFT="${DEV_ALLOW_DRAFT_VAL}"

cd "${API_DIR}"
if [ "${SKIP_MIGRATE}" != "1" ]; then
  echo "Running Alembic migrations on dev RDS..."
  uv run alembic upgrade head
fi

echo "Running full database seed on dev RDS..."
uv run python -m app.cli.seed_full
echo "Dev RDS seeding completed successfully."
