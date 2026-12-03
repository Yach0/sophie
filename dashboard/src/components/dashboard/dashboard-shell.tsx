import { GroupSelector } from './group-selector'
import { SettingsButton } from './settings-button'
import { LogoutButton } from './logout-button'
import { BackButton } from './back-button'
import { WikiButton } from './wiki-button'
import type * as React from 'react'
import { isTelegramMiniApp } from '@/lib/telegram-mini-app'

export function DashboardShell({
  children,
  actions,
  header,
}: {
  children: React.ReactNode
  actions?: React.ReactNode
  header?: React.ReactNode
}) {
  return (
    <div className="bg-background min-h-screen">
      <div className="pointer-events-none fixed top-[calc(var(--safe-top)+0.5rem)] z-60 flex w-full justify-center px-4">
        <div className="pointer-events-auto flex w-full max-w-6xl items-center justify-between gap-2">
          <div className="flex flex-1 items-center justify-start gap-2">
            {!isTelegramMiniApp && (
              <>
                <BackButton />
                <WikiButton />
              </>
            )}
          </div>

          <div className="flex items-center justify-center">
            <GroupSelector />
          </div>

          <div className="flex flex-1 items-center justify-end gap-2">
            {!isTelegramMiniApp && (
              <>
                <SettingsButton />
                <LogoutButton />
              </>
            )}
          </div>
        </div>
      </div>

      <main
        className="mx-auto w-full max-w-6xl px-4 lg:px-8 pt-24 pb-[calc(var(--safe-top)+var(--safe-bottom)+2rem)]
      flex h-full flex-col bg-background"
      >
        {header && (
          <div className="hidden lg:flex items-center justify-center py-4 mb-4">
            {header}
          </div>
        )}

        {actions && (
          <div className="flex items-center justify-between py-5">
            {actions}
          </div>
        )}

        {children}
      </main>
    </div>
  )
}
