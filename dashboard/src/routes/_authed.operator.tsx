import { Link, Outlet, createFileRoute, redirect } from '@tanstack/react-router'
import { t } from 'ttag'
import { buttonVariants } from '@/components/ui/button'
import { useLocale } from '@/shared/i18n'

export const Route = createFileRoute('/_authed/operator')({
  beforeLoad: ({ context }) => {
    if (!context.session.is_operator)
      throw redirect({ to: '/', search: { pick: true }, replace: true })
  },
  component: OperatorLayout,
})

function OperatorLayout() {
  useLocale()
  return (
    <section className="grid gap-5">
      <h1 className="text-2xl font-semibold">{t`Operator`}</h1>
      <nav aria-label={t`Operator tools`} className="flex flex-wrap gap-2">
        <Link
          to="/operator/ai-catalog"
          className={buttonVariants({ variant: 'outline' })}
          activeProps={{ className: 'border-primary text-primary' }}
        >{t`AI catalog`}</Link>
        <Link
          to="/operator/feature-flags"
          className={buttonVariants({ variant: 'outline' })}
          activeProps={{ className: 'border-primary text-primary' }}
        >{t`Feature flags`}</Link>
      </nav>
      <Outlet />
    </section>
  )
}
