import { DevSupport } from '@react-buddy/ide-toolbox'
import { TanStackDevtools } from '@tanstack/react-devtools'
import { QueryClientProvider } from '@tanstack/react-query'
import { ReactQueryDevtoolsPanel } from '@tanstack/react-query-devtools'
import { TanStackRouterDevtoolsPanel } from '@tanstack/react-router-devtools'
import type { ReactElement, ReactNode } from 'react'

import { TMAViewport } from '@/components/tma/t-m-a-viewport'
import { TMABackButton } from '@/components/tma/t-m-a-back-button'
import { TMASettingsButton } from '@/components/tma/t-m-a-settings-button'
import { TMAHeaderColor } from '@/components/tma/t-m-a-header-color'
import { Toaster } from '@/components/ui/sonner'
import { ComponentPreviews } from '@/dev'
import { AuthProvider } from '@/lib/auth-context'
import { GroupProvider } from '@/lib/group-context'
import { queryClient as globalQueryClient } from '@/lib/query-client'
import { isTelegramMiniApp } from '@/lib/telegram-mini-app'
import { ThemeProvider } from '@/lib/theme-provider'

function OptionalDevSupport({ children }: { children: ReactElement }) {
  if (!import.meta.env.DEV) {
    return <>{children}</>
  }

  return (
    <DevSupport ComponentPreviews={ComponentPreviews}>{children}</DevSupport>
  )
}

function AppDevtools() {
  if (!import.meta.env.DEV) {
    return null
  }

  return (
    <TanStackDevtools
      config={{
        position: 'bottom-right',
        openHotkey: ['Control', 'Alt', 'D'],
        hideUntilHover: true,
      }}
      plugins={[
        {
          name: 'Tanstack Router',
          render: <TanStackRouterDevtoolsPanel />,
        },
        {
          name: 'React Query',
          render: <ReactQueryDevtoolsPanel />,
        },
      ]}
    />
  )
}

export function AppProviders({ children }: { children: ReactNode }) {
  return (
    <OptionalDevSupport>
      <QueryClientProvider client={globalQueryClient}>
        <ThemeProvider defaultTheme="system" storageKey="sophiehub-ui-theme">
          <AuthProvider>
            <GroupProvider>
              {isTelegramMiniApp ? (
                <>
                  <TMAViewport />
                  <TMABackButton />
                  <TMASettingsButton />
                  <TMAHeaderColor />
                </>
              ) : null}
              {children}
              <Toaster />
              <AppDevtools />
            </GroupProvider>
          </AuthProvider>
        </ThemeProvider>
      </QueryClientProvider>
    </OptionalDevSupport>
  )
}
