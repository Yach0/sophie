import {
  mkdirSync,
  mkdtempSync,
  readFileSync,
  readdirSync,
  rmSync,
  writeFileSync,
} from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { spawnSync } from 'node:child_process'
import { createRequire } from 'node:module'

const require = createRequire(import.meta.url)
const cli = require.resolve('ttag-cli/bin/ttag')

function ttag(args: Array<string>): string {
  const result = spawnSync(process.execPath, [cli, ...args], {
    encoding: 'utf8',
  })
  if (result.error) throw result.error
  if (result.status !== 0) throw new Error(result.stderr || result.stdout)
  return result.stdout
}

const catalogPath = 'locales/dashboard.pot'

function extract(target: string) {
  ttag([
    'extract',
    '--sortByMsgid',
    '--extractLocation',
    'never',
    '--output',
    target,
    '--ignore',
    '**/*.{test,spec}.{ts,tsx}',
    'src/**/*.{ts,tsx}',
  ])
}

mkdirSync('locales', { recursive: true })

switch (process.argv[2]) {
  case 'extract': {
    extract(process.argv[3] ?? catalogPath)
    break
  }
  case 'check': {
    const temp = mkdtempSync(join(tmpdir(), 'sophie-pot-'))
    try {
      const target = join(temp, 'dashboard.pot')
      extract(target)
      if (!readFileSync(target).equals(readFileSync(catalogPath))) {
        throw new Error(
          'Dashboard translations are stale. Run bun run i18n:extract.',
        )
      }
    } finally {
      rmSync(temp, { recursive: true, force: true })
    }
    break
  }
  case 'compile': {
    for (const locale of readdirSync('locales', { withFileTypes: true })) {
      if (!locale.isDirectory()) continue
      const root = join('locales', locale.name)
      const po = join(root, 'dashboard.po')
      if (!readdirSync(root).includes('dashboard.po')) continue
      const catalog = ttag(['po2json', po, '--pretty'])
      writeFileSync(join(root, 'dashboard.json'), catalog)
    }
    break
  }
  default:
    throw new Error('Use extract, check or compile')
}
