import { Navigate, createFileRoute } from '@tanstack/react-router'
import { IconBrandTelegram } from '@tabler/icons-react'
import { Loader2 } from 'lucide-react'

import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { Button } from '@/components/animate-ui/components/buttons/button'
import { useAuth } from '@/lib/auth-context'
import { TelegramLoginWidget } from '@/components/auth/telegram-login-widget'
import { cn } from '@/lib/utils'
import { settings } from '@/lib/settings'

export const Route = createFileRoute('/login')({
  component: LoginPage,
})

function LoginPage() {
  const { isLoading, isAuthenticated } = useAuth()

  if (isAuthenticated) {
    return <Navigate to="/" />
  }

  return (
    <div className="flex min-h-screen items-center justify-center p-4">
      <Card className="w-full max-w-md border-none bg-transparent shadow-none">
        <CardHeader className="space-y-6 text-center">
          <div className="flex justify-center">
            <div className="rounded-2xl bg-primary/10 p-4 ring-1 ring-primary/20">
              <IconBrandTelegram
                className="h-10 w-10 text-primary"
                stroke={1.5}
              />
            </div>
          </div>
          <div className="space-y-2">
            <CardTitle className="text-2xl font-semibold tracking-tight">
              Login to SophieHub
            </CardTitle>
            <CardDescription className="text-balance text-base">
              Sign in with your Telegram account to access the dashboard.
            </CardDescription>
          </div>
        </CardHeader>
        <CardContent className="flex flex-col items-center gap-6">
          <div className="relative flex min-h-10 w-full flex-col items-center justify-center">
            <div
              className={cn(
                'transition-opacity duration-200',
                isLoading ? 'pointer-events-none opacity-0' : 'opacity-100',
              )}
            >
              <TelegramLoginWidget
                botName={settings.telegramBotName}
                authUrl="/widget-login"
              />
            </div>
            {isLoading && (
              <div className="absolute inset-0 flex items-center justify-center">
                <Loader2 className="h-6 w-6 animate-spin text-primary" />
              </div>
            )}
          </div>

          <div className="flex w-full flex-col items-center gap-4">
            <div className="relative w-full">
              <div className="absolute inset-0 flex items-center">
                <span className="w-full border-t border-muted" />
              </div>
              <div className="relative flex justify-center text-xs uppercase">
                <span className="bg-background px-2 text-muted-foreground">
                  Or open in app
                </span>
              </div>
            </div>

            <Button size="lg" variant="outline" className="w-full" asChild>
              <a
                href="https://t.me/rSophieBot"
                target="_blank"
                rel="noopener noreferrer"
                aria-label="Open Sophie Bot in Telegram"
                className="flex items-center gap-2"
              >
                Open Sophie Bot
              </a>
            </Button>
          </div>
        </CardContent>
      </Card>
    </div>
  )
}
