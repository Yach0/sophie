import { useState } from 'react'
import { IconSettings } from '@tabler/icons-react'
import { SettingsDialog } from './settings-dialog'
import { dashboardHeaderButtonClassName } from './header-button-styles'
import { Button } from '@/components/animate-ui/components/buttons/button'

export function SettingsButton() {
  const [isOpen, setIsOpen] = useState(false)

  return (
    <>
      <Button
        variant="outline"
        size="sm"
        className={dashboardHeaderButtonClassName}
        onClick={() => setIsOpen(true)}
        aria-label="Settings"
      >
        <IconSettings size={16} stroke={1.5} />
        <span className="hidden sm:inline">Settings</span>
      </Button>
      <SettingsDialog open={isOpen} onOpenChange={setIsOpen} />
    </>
  )
}
