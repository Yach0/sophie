import { createFileRoute } from '@tanstack/react-router'
import { FederationsList } from '@/features/federations/federations-list'

export const Route = createFileRoute('/_authed/federations/')({
  component: FederationsList,
})
