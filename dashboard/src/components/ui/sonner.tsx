import { Toaster as Sonner } from 'sonner'
import {
  IconAlertOctagon,
  IconAlertTriangle,
  IconCircleCheck,
  IconInfoCircle,
  IconLoader,
} from '@tabler/icons-react'
import type { ToasterProps } from 'sonner'
import { useTheme } from '@/lib/theme-provider'

const Toaster = ({ ...props }: ToasterProps) => {
  const { theme = 'system' } = useTheme()

  return (
    <Sonner
      richColors
      position="top-center"
      theme={theme}
      className="toaster group"
      icons={{
        success: <IconCircleCheck className="size-6" />,
        info: <IconInfoCircle className="size-6" />,
        warning: <IconAlertTriangle className="size-6" />,
        error: <IconAlertOctagon className="size-6" />,
        loading: <IconLoader className="size-6 animate-spin" />,
      }}
      offset={{
        top: '4vh',
      }}
      mobileOffset={{
        top: '10vh',
      }}
      swipeDirections={['right', 'left', 'top']}
      style={
        {
          '--normal-bg': 'var(--popover)',
          '--normal-text': 'var(--popover-foreground)',
          '--normal-border': 'var(--border)',
          '--border-radius': 'var(--radius)',
        } as React.CSSProperties
      }
      toastOptions={{
        classNames: {
          toast: 'cn-toast',
        },
      }}
      {...props}
    />
  )
}

export { Toaster }
