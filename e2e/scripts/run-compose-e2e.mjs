import { spawnSync } from 'node:child_process'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const scriptDir = path.dirname(fileURLToPath(import.meta.url))
const e2eDir = path.resolve(scriptDir, '..')
const repoRoot = path.resolve(e2eDir, '..')

const rawArgs = process.argv.slice(2)
const usePublished = rawArgs.includes('--published')
const keepUp = rawArgs.includes('--keep-up')
const playwrightArgs = rawArgs.filter(
  (arg) => arg !== '--published' && arg !== '--keep-up',
)

const webPort = process.env.WEB_PORT ?? '3000'
const composeEnv = {
  ...process.env,
  APP_ENV: 'test',
  AUTH_MODE: 'test',
  WEB_PORT: webPort,
  ...(usePublished
    ? { COMPOSE_FILE: 'compose.yml:compose.published.yaml' }
    : {}),
}

function run(
  command,
  args,
  { cwd = repoRoot, env = composeEnv, allowFailure = false } = {},
) {
  const result = spawnSync(command, args, {
    cwd,
    env,
    stdio: 'inherit',
    shell: process.platform === 'win32',
  })
  if (result.error) {
    if (allowFailure) {
      return result
    }
    throw result.error
  }
  if (!allowFailure && result.status !== 0) {
    throw new Error(
      `Command failed (${result.status}): ${command} ${args.join(' ')}`,
    )
  }
  return result
}

let exitCode = 0

try {
  if (usePublished) {
    run('docker', ['compose', 'build', 'postgres'])
    run('docker', ['compose', 'pull', 'api', 'web', 'crawler'])
  }

  run('docker', [
    'compose',
    'up',
    '-d',
    usePublished ? '--no-build' : '--build',
    '--wait',
    '--wait-timeout',
    '180',
  ])

  run('docker', ['compose', 'exec', '-T', 'api', 'alembic', 'upgrade', 'head'])
  run('docker', ['compose', 'exec', '-T', 'api', 'python', '-m', 'app.cli.seed_e2e'])
  run('docker', [
    'compose',
    'exec',
    '-T',
    'api',
    'python',
    '-m',
    'app.modules.identity.cli',
    'grant-role',
    '--clerk-user-id',
    'e2e_catalog_admin',
    '--role',
    'catalog_administrator',
    '--reason',
    'E2E catalog admin bootstrap',
  ])

  run('pnpm', ['exec', 'playwright', 'test', ...playwrightArgs], {
    cwd: e2eDir,
    env: {
      ...composeEnv,
      E2E_BASE_URL: process.env.E2E_BASE_URL ?? `http://localhost:${webPort}`,
    },
  })
} catch (error) {
  exitCode = 1
  console.error(error instanceof Error ? error.message : String(error))
  run('docker', ['compose', 'logs', '--no-color'], { allowFailure: true })
} finally {
  if (!keepUp) {
    run('docker', ['compose', 'down', '-v'], { allowFailure: true })
  }
}

process.exit(exitCode)
