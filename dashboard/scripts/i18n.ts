import { mkdirSync, readdirSync, writeFileSync } from 'node:fs'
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

mkdirSync('locales', { recursive: true })

switch (process.argv[2]) {
  case 'extract': {
    const target = process.argv[3] ?? 'locales/dashboard.pot'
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
    throw new Error('Use extract or compile')
}
