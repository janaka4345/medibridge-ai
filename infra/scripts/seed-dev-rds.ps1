<#
.SYNOPSIS
    Manually seed the AWS dev RDS database from your laptop via AWS SSM.

.DESCRIPTION
    By default, opens an AWS SSM port-forwarding tunnel through the dev EC2 instance
    to the private RDS PostgreSQL instance, fetches /medibridge/dev/DATABASE_URL from
    SSM Parameter Store, runs Alembic migrations (unless -SkipMigrate), and runs
    `python -m app.cli.seed_full` from the local `apps/api` workspace.

    Pass -ViaEc2 to instead execute `python -m app.cli.seed_full` inside the already-
    deployed `api` Docker container on EC2 via `aws ssm send-command`.
#>
[CmdletBinding()]
param(
    [string]$Region = $(if ($env:AWS_REGION) { $env:AWS_REGION } else { "ap-southeast-2" }),
    [string]$InstanceId = $env:EC2_INSTANCE_ID,
    [string]$RdsHost = $env:RDS_HOST,
    [int]$RdsPort = 5432,
    [int]$LocalPort = 15432,
    [switch]$SkipMigrate,
    [switch]$ViaEc2
)

$ErrorActionPreference = "Stop"

if ([string]::IsNullOrWhiteSpace($InstanceId)) {
    throw "EC2 instance ID is required. Pass -InstanceId <id> or set the EC2_INSTANCE_ID environment variable."
}

$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..\..")
$ApiDir = Join-Path $RepoRoot "apps\api"

function Assert-CommandExists {
    param([string]$Name, [string]$Hint)
    if (-not (Get-Command $Name -ErrorAction SilentlyContinue)) {
        throw "Required command '$Name' was not found. $Hint"
    }
}

Assert-CommandExists -Name "aws" -Hint "Install AWS CLI v2."

Write-Host "Checking AWS session..." -ForegroundColor Cyan
$null = aws sts get-caller-identity --region $Region --output json 2>&1
if ($LASTEXITCODE -ne 0) {
    Write-Error "AWS session is not active or has expired. Run 'aws login' (or configure credentials) and retry."
    exit 1
}

if ($ViaEc2) {
    Write-Host "Running seed_full on EC2 ($InstanceId) via SSM SendCommand..." -ForegroundColor Cyan
    $remoteCmd = @(
        "set -eu",
        "cd /opt/medibridge",
        'export COMPOSE_FILE="compose.yml:compose.published.yaml:compose.dev.yaml"',
        'export MEDIBRIDGE_DEV_ENV_FILE="/run/medibridge/dev.env"',
        "docker compose run --rm --no-deps api alembic upgrade head",
        "docker compose run --rm --no-deps api python -m app.cli.seed_full"
    ) -join "`n"

    $paramsJson = @{ commands = @($remoteCmd) } | ConvertTo-Json -Compress
    $commandId = aws ssm send-command `
        --region $Region `
        --instance-ids $InstanceId `
        --document-name "AWS-RunShellScript" `
        --comment "Manual full DB seed on dev RDS" `
        --timeout-seconds 600 `
        --parameters $paramsJson `
        --query "Command.CommandId" `
        --output text

    if ($LASTEXITCODE -ne 0 -or [string]::IsNullOrWhiteSpace($commandId)) {
        throw "Failed to dispatch SSM command."
    }

    Write-Host "SSM Command ID: $commandId"
    $status = "Pending"
    for ($i = 0; $i -lt 90; $i++) {
        Start-Sleep -Seconds 3
        $status = aws ssm get-command-invocation `
            --region $Region `
            --command-id $commandId `
            --instance-id $InstanceId `
            --query "Status" `
            --output text 2>$null
        if ($status -in @("Success", "Failed", "TimedOut", "Cancelled", "Cancelling")) {
            break
        }
        Write-Host "SSM status: $status..."
    }

    $invocation = aws ssm get-command-invocation `
        --region $Region `
        --command-id $commandId `
        --instance-id $InstanceId `
        --output json | ConvertFrom-Json

    if ($invocation.StandardOutputContent) {
        Write-Host "=== SSM Standard Output ==="
        Write-Host $invocation.StandardOutputContent
    }
    if ($invocation.StandardErrorContent) {
        Write-Host "=== SSM Standard Error ==="
        Write-Host $invocation.StandardErrorContent
    }
    if ($status -ne "Success") {
        throw "SSM seed command failed with status: $status"
    }
    exit 0
}

Assert-CommandExists -Name "session-manager-plugin" -Hint "Install the AWS Session Manager plugin."
Assert-CommandExists -Name "uv" -Hint "Install uv (https://docs.astral.sh/uv/)."

Write-Host "Fetching /medibridge/dev/* parameters from AWS SSM Parameter Store..." -ForegroundColor Cyan
$rawDbUrl = aws ssm get-parameter `
    --region $Region `
    --name "/medibridge/dev/DATABASE_URL" `
    --with-decryption `
    --query "Parameter.Value" `
    --output text
if ($LASTEXITCODE -ne 0 -or [string]::IsNullOrWhiteSpace($rawDbUrl)) {
    throw "Failed to fetch /medibridge/dev/DATABASE_URL from SSM."
}

$devAllowDraft = aws ssm get-parameter `
    --region $Region `
    --name "/medibridge/dev/DEV_ALLOW_DRAFT" `
    --with-decryption `
    --query "Parameter.Value" `
    --output text 2>$null
if ([string]::IsNullOrWhiteSpace($devAllowDraft)) {
    $devAllowDraft = "true"
}

if ([string]::IsNullOrWhiteSpace($RdsHost)) {
    $RdsHost = python -c "import sys; from urllib.parse import urlsplit; print(urlsplit(sys.argv[1]).hostname or '')" $rawDbUrl.Trim()
    if ($LASTEXITCODE -ne 0 -or [string]::IsNullOrWhiteSpace($RdsHost)) {
        throw "Could not derive RDS host from /medibridge/dev/DATABASE_URL. Pass -RdsHost <host> or set RDS_HOST."
    }
}

$ssmParams = "host=$RdsHost,portNumber=$RdsPort,localPortNumber=$LocalPort"
Write-Host "Starting SSM port-forwarding tunnel (127.0.0.1:$LocalPort -> ${RdsHost}:$RdsPort)..." -ForegroundColor Cyan

$tunnelProc = Start-Process -FilePath "aws" `
    -ArgumentList @(
        "ssm", "start-session",
        "--region", $Region,
        "--target", $InstanceId,
        "--document-name", "AWS-StartPortForwardingSessionToRemoteHost",
        "--parameters", $ssmParams
    ) `
    -NoNewWindow `
    -PassThru

$origAppEnv = $env:APP_ENV
$origDbUrl = $env:DATABASE_URL
$origAllowDraft = $env:DEV_ALLOW_DRAFT

try {
    $connected = $false
    for ($i = 0; $i -lt 30; $i++) {
        if ($tunnelProc.HasExited) {
            throw "SSM port-forwarding session exited prematurely with code $($tunnelProc.ExitCode)."
        }
        $tcp = New-Object System.Net.Sockets.TcpClient
        try {
            $asyncResult = $tcp.BeginConnect("127.0.0.1", $LocalPort, $null, $null)
            if ($asyncResult.AsyncWaitHandle.WaitOne(500)) {
                $tcp.EndConnect($asyncResult)
                $connected = $true
                break
            }
        }
        catch {
            # Port not ready yet
        }
        finally {
            $tcp.Dispose()
        }
        Start-Sleep -Milliseconds 500
    }

    if (-not $connected) {
        throw "Timed out waiting for SSM tunnel on 127.0.0.1:$LocalPort."
    }

    Write-Host "SSM tunnel established on 127.0.0.1:$LocalPort." -ForegroundColor Green

    $tunneledDbUrl = python -c @"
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
"@ $rawDbUrl.Trim() $LocalPort

    if ($LASTEXITCODE -ne 0 -or [string]::IsNullOrWhiteSpace($tunneledDbUrl)) {
        throw "Failed to construct tunneled DATABASE_URL."
    }

    $env:APP_ENV = "dev"
    $env:DATABASE_URL = $tunneledDbUrl.Trim()
    $env:DEV_ALLOW_DRAFT = $devAllowDraft.Trim()

    Push-Location $ApiDir
    try {
        if (-not $SkipMigrate) {
            Write-Host "Running Alembic migrations on dev RDS..." -ForegroundColor Cyan
            uv run alembic upgrade head
            if ($LASTEXITCODE -ne 0) {
                throw "Alembic migration failed with exit code $LASTEXITCODE."
            }
        }

        Write-Host "Running full database seed on dev RDS..." -ForegroundColor Cyan
        uv run python -m app.cli.seed_full
        if ($LASTEXITCODE -ne 0) {
            throw "seed_full failed with exit code $LASTEXITCODE."
        }
    }
    finally {
        Pop-Location
    }

    Write-Host "Dev RDS seeding completed successfully." -ForegroundColor Green
}
finally {
    $env:APP_ENV = $origAppEnv
    $env:DATABASE_URL = $origDbUrl
    $env:DEV_ALLOW_DRAFT = $origAllowDraft

    if ($tunnelProc -and -not $tunnelProc.HasExited) {
        Write-Host "Closing SSM port-forwarding tunnel..." -ForegroundColor Cyan
        Stop-Process -Id $tunnelProc.Id -Force -ErrorAction SilentlyContinue
    }
}
