import { Link, Outlet, createFileRoute } from '@tanstack/react-router'
import { t } from 'ttag'
import { buttonVariants } from '@/components/ui/button'
import { useLocale } from '@/shared/i18n'

export const Route = createFileRoute('/_authed/federations')({
  component: FederationsLayout,
})

function FederationsLayout() {
  useLocale()
  return (
    <section className="grid min-w-0 gap-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h1 className="text-2xl font-semibold">{t`Federations`}</h1>
        <Link
          to="/federations"
          className={buttonVariants({ variant: 'outline', size: 'sm' })}
          activeOptions={{ exact: true }}
          activeProps={{ className: 'hidden' }}
        >{t`All federations`}</Link>
      </div>
      <Outlet />
    </section>
  )
}
