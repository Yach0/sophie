import { IconExternalLink } from '@tabler/icons-react'
import type {
  ButtonStyle,
  MessageButton,
} from '@/components/telegram-editor/types'
import { cn } from '@/lib/utils'

interface MessageButtonsProps {
  buttons: Array<MessageButton>
  isUser?: boolean
}

const BUTTON_STYLE_CLASSES: Record<ButtonStyle, string> = {
  none: 'bg-black/5 dark:bg-white/10 hover:bg-black/10 dark:hover:bg-white/20',
  primary: 'bg-primary/20 hover:bg-primary/30 text-primary dark:text-primary',
  success:
    'bg-green-500/20 hover:bg-green-500/30 text-green-700 dark:text-green-300',
  danger: 'bg-destructive/20 hover:bg-destructive/30 text-destructive',
}

function getButtonStyleClasses(style?: ButtonStyle, isUser?: boolean): string {
  if (isUser) {
    return 'bg-white/20 hover:bg-white/30 text-white'
  }
  return BUTTON_STYLE_CLASSES[style || 'none']
}

export function MessageButtons({ buttons, isUser }: MessageButtonsProps) {
  if (buttons.length === 0) return null

  const rows: Array<Array<MessageButton>> = []
  let currentRow: Array<MessageButton> = []

  buttons.forEach((btn, index) => {
    if (index === 0 || !btn.isSameRow) {
      if (currentRow.length) rows.push(currentRow)
      currentRow = [btn]
    } else {
      currentRow.push(btn)
    }
  })
  if (currentRow.length) rows.push(currentRow)

  return (
    <div className="flex flex-col gap-1 pt-2">
      {rows.map((row) => (
        <div key={row.map((btn) => btn.id).join('-')} className="flex gap-1">
          {row.map((btn) => (
            <button
              type="button"
              key={btn.id}
              className={cn(
                'flex-1 px-3 py-2.5 text-sm font-medium transition-colors rounded-md truncate relative overflow-hidden',
                getButtonStyleClasses(btn.style, isUser),
              )}
              title={btn.value}
            >
              <span className="flex items-center justify-center gap-1">
                {btn.text}
                {btn.type === 'btnurl' && (
                  <IconExternalLink size={10} className="opacity-70" />
                )}
              </span>
            </button>
          ))}
        </div>
      ))}
    </div>
  )
}
