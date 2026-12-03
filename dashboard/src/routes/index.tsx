import { Link, createFileRoute } from '@tanstack/react-router'
import { DashboardShell } from '@/components/dashboard/dashboard-shell'
import { modules } from '@/lib/modules'

export const Route = createFileRoute('/')({
  component: Index,
})

function Index() {
  return (
    <DashboardShell>
      <div className="py-24">
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {modules.map((module) => (
            <Link
              key={module.to}
              to={module.to}
              className="bg-card hover:bg-accent/50 group relative flex flex-col gap-4 rounded-3xl border p-6 transition-colors"
            >
              <div
                className={`flex h-12 w-12 items-center justify-center rounded-2xl bg-white/5 ${module.color}`}
              >
                <module.icon size={28} stroke={1.5} />
              </div>
              <div>
                <h2 className="text-xl font-semibold">{module.label}</h2>
                <p className="text-muted-foreground mt-1 text-sm">
                  {module.description}
                </p>
              </div>
            </Link>
          ))}
        </div>
      </div>
    </DashboardShell>
  )
}
