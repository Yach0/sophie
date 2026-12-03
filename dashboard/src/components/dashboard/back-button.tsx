import { IconArrowLeft } from '@tabler/icons-react'
import { useRouter, useRouterState } from '@tanstack/react-router'
import { Button } from '@/components/animate-ui/components/buttons/button'

export function BackButton() {
  const router = useRouter()
  const canGoBack = useRouterState({
    select: (state) => state.location.pathname !== '/',
  })

  if (!canGoBack) return null

  return (
    <Button
      variant="outline"
      size="sm"
      className="rounded-full border-none bg-black/25 dark:bg-black/25 px-3 py-0.5 text-xs text-white shadow-none backdrop-blur-md hover:bg-black/40 transition-colors [&_svg]:!text-white h-8"
      onClick={() => router.history.back()}
      title="Back"
    >
      <IconArrowLeft size={16} stroke={1.5} />
      <span className="hidden sm:inline">Back</span>
    </Button>
  )
}
