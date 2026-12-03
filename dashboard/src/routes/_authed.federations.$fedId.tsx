import { createFileRoute } from '@tanstack/react-router'
import { FederationDetail } from '@/features/federations/federation-detail'

export const Route = createFileRoute('/_authed/federations/$fedId')({
  component: Page,
})

function Page() {
  const { fedId } = Route.useParams()
  const { session } = Route.useRouteContext()
  const navigate = Route.useNavigate()
  return (
    <FederationDetail
      key={fedId}
      fedId={fedId}
      userId={session.user_iid}
      operator={session.is_operator}
      onDeleted={() => navigate({ to: '/federations', replace: true })}
    />
  )
}
