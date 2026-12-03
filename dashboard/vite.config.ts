import { defineConfig, loadEnv } from 'vite'
import { devtools } from '@tanstack/devtools-vite'
import { tanstackStart } from '@tanstack/react-start/plugin/vite'
import viteReact from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

const config = defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), 'VITE_')
  const proxyPath = env.VITE_PROXY_PATH || '/api'
  const proxyTarget = env.VITE_PROXY_TARGET || 'http://127.0.0.1:8075'
  const escapedProxyPath = proxyPath.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
  const proxyPathRegex = new RegExp(`^${escapedProxyPath}(?=/|$)`)

  return {
    plugins: [
      mode === 'test' ? null : tanstackStart(),
      mode === 'development' ? devtools() : null,
      tailwindcss(),
      viteReact(),
    ],
    resolve: {
      tsconfigPaths: true,
    },
    server: {
      strictPort: true,
      proxy: {
        [proxyPathRegex.source]: {
          rewrite: (path) => path.replace(proxyPathRegex, '') || '/',
          target: proxyTarget,
          changeOrigin: true,
          secure: env.VITE_PROXY_INSECURE !== 'true',
        },
      },
    },
    test: {
      environment: 'jsdom',
    },
  }
})

export default config
