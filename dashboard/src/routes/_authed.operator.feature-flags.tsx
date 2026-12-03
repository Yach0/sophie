import { createFileRoute } from '@tanstack/react-router'
import { FeatureFlagsPage } from '@/features/operator/feature-flags/feature-flags-page'

export const Route = createFileRoute('/_authed/operator/feature-flags')({
  component: FeatureFlagsPage,
})
