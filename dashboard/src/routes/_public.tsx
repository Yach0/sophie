import { Outlet, createFileRoute } from '@tanstack/react-router'
import { requireAnonymous, validateAuthSearch } from '@/features/auth/guards'

export const Route = createFileRoute('/_public')({
  validateSearch: validateAuthSearch,
  beforeLoad: ({ context, search }) =>
    requireAnonymous(context.queryClient, search.redirect),
  component: PublicLayout,
})

function PublicLayout() {
  return (
    <main className="grid min-h-svh place-items-center px-4 py-10">
      <section className="grid w-full max-w-sm gap-5 rounded-2xl border bg-card p-6 shadow-sm">
        <p className="font-semibold tracking-tight text-primary">SophieHub</p>
        <Outlet />
      </section>
    </main>
  )
}
