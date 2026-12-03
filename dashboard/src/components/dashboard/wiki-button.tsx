import { IconBook } from '@tabler/icons-react'
import { dashboardHeaderButtonClassName } from './header-button-styles'
import { Button } from '@/components/animate-ui/components/buttons/button'

export function WikiButton() {
  return (
    <Button
      variant="outline"
      size="sm"
      className={dashboardHeaderButtonClassName}
      onClick={() =>
        window.open('https://sophie-wiki.orangefox.tech/', '_blank')
      }
      title="Wiki"
    >
      <IconBook size={16} stroke={1.5} />
      <span className="hidden sm:inline">Wiki</span>
    </Button>
  )
}
