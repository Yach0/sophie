import { createFileRoute } from '@tanstack/react-router'
import { CatalogPage } from '@/features/operator/ai-catalog/catalog-page'

export const Route = createFileRoute('/_authed/operator/ai-catalog')({
  component: CatalogPage,
})
