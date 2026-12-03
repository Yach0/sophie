import { IconLogout } from '@tabler/icons-react'
import { dashboardHeaderButtonClassName } from './header-button-styles'
import { useAuth } from '@/lib/auth-context'
import { Button } from '@/components/animate-ui/components/buttons/button'

export function LogoutButton() {
  const { logout } = useAuth()

  return (
    <Button
      variant="outline"
      size="sm"
      className={dashboardHeaderButtonClassName}
      onClick={logout}
      title="Logout"
    >
      <IconLogout size={16} stroke={1.5} />
      <span className="hidden sm:inline">Logout</span>
    </Button>
  )
}
