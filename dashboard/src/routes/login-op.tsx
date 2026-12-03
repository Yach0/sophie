import { createFileRoute, useNavigate } from '@tanstack/react-router'
import { useState } from 'react'
import { IconKey } from '@tabler/icons-react'
import { useAuth } from '@/lib/auth-context'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { Button } from '@/components/animate-ui/components/buttons/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'

export const Route = createFileRoute('/login-op')({
  component: LoginPageOp,
})

function LoginPageOp() {
  const [token, setToken] = useState('')
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const { loginOperator } = useAuth()
  const navigate = useNavigate()

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!token.trim()) return

    setIsSubmitting(true)
    setError(null)

    try {
      await loginOperator(token)
      navigate({ to: '/notes' })
    } catch (err) {
      setError('Invalid operator token. Please try again.')
      console.error('Operator login failed:', err)
      setIsSubmitting(false)
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center p-4">
      <Card className="w-full max-w-md border-none bg-transparent shadow-none">
        <CardHeader className="text-center space-y-6">
          <div className="flex justify-center">
            <div className="rounded-2xl bg-primary/10 p-4 ring-1 ring-primary/20">
              <IconKey className="h-10 w-10 text-primary" stroke={1.5} />
            </div>
          </div>
          <div className="space-y-2">
            <CardTitle className="text-2xl font-semibold tracking-tight">
              Operator Login
            </CardTitle>
            <CardDescription className="text-base text-balance">
              Enter your operator token to access the dashboard.
            </CardDescription>
          </div>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSubmit} className="space-y-4">
            <div className="space-y-2">
              <Label htmlFor="token">Operator Token</Label>
              <Input
                id="token"
                type="password"
                placeholder="Enter token..."
                value={token}
                onChange={(e) => setToken(e.target.value)}
                disabled={isSubmitting}
                required
              />
              {error && (
                <p className="text-sm font-medium text-destructive">{error}</p>
              )}
            </div>
            <Button
              type="submit"
              className="w-full"
              disabled={isSubmitting || !token.trim()}
            >
              {isSubmitting ? 'Logging in...' : 'Login'}
            </Button>
          </form>
        </CardContent>
      </Card>
    </div>
  )
}
