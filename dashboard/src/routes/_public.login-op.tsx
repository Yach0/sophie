import { useForm } from '@tanstack/react-form'
import { Link, createFileRoute, useRouter } from '@tanstack/react-router'
import { t } from 'ttag'
import { z } from 'zod'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { useOperatorLoginMutation } from '@/features/auth/api'
import { getApiErrorMessage } from '@/shared/api/errors'
import { useLocale } from '@/shared/i18n'

export const Route = createFileRoute('/_public/login-op')({
  component: OperatorLoginPage,
})

function OperatorLoginPage() {
  useLocale()
  const router = useRouter()
  const { redirect } = Route.useSearch()
  const login = useOperatorLoginMutation()
  const form = useForm({
    defaultValues: { token: '' },
    validators: {
      onSubmit: z.object({
        token: z.string().min(1, t`Enter your operator token.`),
      }),
    },
    onSubmit: async ({ value }) => {
      const session = await login.mutateAsync(value).catch(() => null)
      if (session) {
        form.reset()
        await router.navigate({
          href: redirect ?? (session.is_operator ? '/operator' : '/'),
          replace: true,
        })
      }
    },
  })

  return (
    <>
      <h1 className="text-2xl font-semibold">{t`Operator sign-in`}</h1>
      <form
        className="grid gap-4"
        onSubmit={(event) => {
          event.preventDefault()
          void form.handleSubmit()
        }}
      >
        <form.Field name="token">
          {(field) => (
            <div className="grid gap-2">
              <Label htmlFor={field.name}>{t`Operator token`}</Label>
              <Input
                id={field.name}
                type="password"
                autoComplete="current-password"
                value={field.state.value}
                onBlur={field.handleBlur}
                onChange={(event) =>
                  field.handleChange(event.currentTarget.value)
                }
                aria-invalid={field.state.meta.errors.length > 0}
              />
              {field.state.meta.errors.map(
                (error) =>
                  error && (
                    <p
                      key={error.message}
                      role="alert"
                      className="text-sm text-destructive"
                    >
                      {error.message}
                    </p>
                  ),
              )}
            </div>
          )}
        </form.Field>
        {login.error && (
          <p role="alert" className="text-sm text-destructive">
            {getApiErrorMessage(login.error)}
          </p>
        )}
        <Button type="submit" disabled={login.isPending}>
          {login.isPending ? t`Signing in…` : t`Sign in`}
        </Button>
      </form>
      <Link
        to="/login"
        search={{ redirect }}
        className="w-fit text-sm text-primary underline"
      >{t`Sign in with Telegram`}</Link>
    </>
  )
}
