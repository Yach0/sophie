import { defineConfig, loadEnv } from 'vite'
import { devtools } from '@tanstack/devtools-vite'
import { tanstackStart } from '@tanstack/react-start/plugin/vite'
import viteReact from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

export default defineConfig(({ mode }) => {
  if (mode === 'development') {
    const env = loadEnv(mode, process.cwd(), ['API_INTERNAL_URL', 'SENTRY_'])
    for (const [name, value] of Object.entries(env)) process.env[name] ??= value
  }

  return {
    plugins: [
      mode === 'test' ? null : tanstackStart(),
      mode === 'development' ? devtools() : null,
      tailwindcss(),
      viteReact(),
    ],
    resolve: { tsconfigPaths: true },
    server: { strictPort: true },
    build: {
      rolldownOptions: {
        output: {
          codeSplitting: {
            groups: [
              {
                name: 'react',
                test: /node_modules\/(?:react|react-dom|scheduler)\//,
              },
            ],
          },
        },
      },
    },
    test: { environment: 'jsdom' },
  }
})
