//  @ts-check

import { tanstackConfig } from '@tanstack/eslint-config'
import reactHooks from 'eslint-plugin-react-hooks'

export default [
  ...tanstackConfig,
  reactHooks.configs.flat['recommended-latest'],
  {
    settings: {
      // Keep the dashboard's existing import groups for path aliases.
      'import-x/internal-regex': '^$',
    },
  },
  {
    ignores: [
      '.output/',
      'eslint.config.js',
      'prettier.config.js',
      'src/lib/api-schema.d.ts',
      'src/components/animate-ui/**',
      'src/components/telegram-editor/blockquote-extension.ts',
      'src/components/telegram-editor/spoiler-extension.ts',
    ],
  },
]
