import { IconArrowLeft, IconMoon, IconSun } from '@tabler/icons-react'
import { Link, createFileRoute } from '@tanstack/react-router'
import * as React from 'react'
import { ChatBubble } from '@/components/chat-bubble'
import {
  TelegramEditorMediaProvider,
  TelegramMarkdownEditor,
  useTelegramEditor,
} from '@/components/telegram-editor'
import { Button } from '@/components/animate-ui/components/buttons/button'
import { cn } from '@/lib/utils'

export const Route = createFileRoute('/editor-test')({
  component: EditorTestPage,
})

function EditorTestPage() {
  if (import.meta.env.PROD) {
    return (
      <div className="flex min-h-screen items-center justify-center">
        <p className="text-muted-foreground">
          This page is only available in development mode.
        </p>
      </div>
    )
  }

  return <EditorTestContent />
}

function EditorTestContent() {
  const { html, setHtml, getTelegramHTML, buttons, setButtons } =
    useTelegramEditor()
  const [theme, setTheme] = React.useState<'light' | 'dark'>(() => {
    if (typeof document === 'undefined') return 'light'

    return document.documentElement.classList.contains('dark')
      ? 'dark'
      : 'light'
  })
  const [isUser, setIsUser] = React.useState(false)
  const [previewTime] = React.useState(() =>
    new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
  )

  React.useEffect(() => {
    if (typeof document !== 'undefined') {
      if (theme === 'dark') {
        document.documentElement.classList.add('dark')
      } else {
        document.documentElement.classList.remove('dark')
      }
    }
  }, [theme])

  const telegramHTML = getTelegramHTML()

  return (
    <TelegramEditorMediaProvider>
      <div className="flex h-screen flex-col overflow-hidden bg-background">
        <header className="flex items-center justify-between border-b px-6 py-3">
          <div className="flex items-center gap-4">
            <Link
              to="/"
              className="text-muted-foreground hover:text-foreground"
            >
              <IconArrowLeft size={20} />
            </Link>
            <h1 className="text-lg font-bold">Editor Test</h1>
          </div>
          <div className="flex items-center gap-4">
            <div className="flex rounded-md border bg-muted/20 p-1">
              <button
                type="button"
                onClick={() => setIsUser(false)}
                className={cn(
                  'rounded-sm px-3 py-1.5 text-xs font-medium transition-all',
                  !isUser
                    ? 'bg-background text-foreground shadow-sm'
                    : 'text-muted-foreground hover:text-foreground',
                )}
              >
                Bot
              </button>
              <button
                type="button"
                onClick={() => setIsUser(true)}
                className={cn(
                  'rounded-sm px-3 py-1.5 text-xs font-medium transition-all',
                  isUser
                    ? 'bg-background text-foreground shadow-sm'
                    : 'text-muted-foreground hover:text-foreground',
                )}
              >
                User
              </button>
            </div>

            <div className="flex items-center gap-1 rounded-md border bg-muted/50 p-1">
              <Button
                variant={theme === 'light' ? 'secondary' : 'ghost'}
                size="icon"
                className="h-7 w-7"
                onClick={() => setTheme('light')}
              >
                <IconSun size={14} />
              </Button>
              <Button
                variant={theme === 'dark' ? 'secondary' : 'ghost'}
                size="icon"
                className="h-7 w-7"
                onClick={() => setTheme('dark')}
              >
                <IconMoon size={14} />
              </Button>
            </div>
          </div>
        </header>

        <div className="grid flex-1 grid-cols-[1fr_1fr] overflow-hidden">
          {/* Editor Panel */}
          <div className="flex flex-col overflow-hidden border-r">
            <div className="border-b bg-muted/20 px-4 py-2">
              <h2 className="text-sm font-semibold text-muted-foreground">
                Editor
              </h2>
            </div>
            <div className="flex-1 overflow-y-auto p-4">
              <TelegramMarkdownEditor
                onChange={setHtml}
                className="min-h-[300px]"
                maxChars={3000}
                buttons={buttons}
                onButtonsChange={setButtons}
              />

              {/* Raw HTML Output */}
              <div className="mt-4">
                <div className="mb-2 text-xs font-semibold uppercase text-muted-foreground">
                  Buttons JSON
                </div>
                <pre className="overflow-x-auto rounded-md border bg-muted/30 p-3 text-xs">
                  <code>{JSON.stringify(buttons, null, 2)}</code>
                </pre>
              </div>

              {/* Raw HTML Output */}
              <div className="mt-4">
                <div className="mb-2 text-xs font-semibold uppercase text-muted-foreground">
                  Raw HTML Output
                </div>
                <pre className="overflow-x-auto rounded-md border bg-muted/30 p-3 text-xs">
                  <code>{html || '(empty)'}</code>
                </pre>
              </div>

              {/* Telegram HTML Output */}
              <div className="mt-4">
                <div className="mb-2 text-xs font-semibold uppercase text-muted-foreground">
                  Telegram HTML Output
                </div>
                <pre className="overflow-x-auto rounded-md border bg-muted/30 p-3 text-xs">
                  <code>{telegramHTML || '(empty)'}</code>
                </pre>
              </div>
            </div>
          </div>

          {/* Preview Panel */}
          <div className="flex flex-col overflow-hidden">
            <div className="border-b bg-muted/20 px-4 py-2">
              <h2 className="text-sm font-semibold text-muted-foreground">
                Chat Bubble Preview
              </h2>
            </div>
            <div className="flex flex-1 flex-col items-center justify-center overflow-y-auto bg-muted/35 p-8">
              <div className="w-full max-w-md">
                {telegramHTML ? (
                  <ChatBubble
                    content={telegramHTML}
                    timestamp={previewTime}
                    isUser={isUser}
                    isRead={isUser}
                    avatarUrl={isUser ? undefined : '/sophie.jpg'}
                    buttons={buttons}
                  />
                ) : (
                  <div className="text-center text-sm text-muted-foreground">
                    Start typing in the editor to see the preview...
                  </div>
                )}
              </div>
            </div>
          </div>
        </div>
      </div>
    </TelegramEditorMediaProvider>
  )
}
