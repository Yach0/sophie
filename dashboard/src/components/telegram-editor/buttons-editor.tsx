import {
  IconArrowRight,
  IconCornerDownRight,
  IconGripVertical,
  IconPlus,
  IconTrash,
} from '@tabler/icons-react'
import { Reorder, useDragControls } from 'motion/react'
import { t } from 'ttag'
import type { ButtonStyle, ButtonType, MessageButton } from './types'
import { Button } from '@/components/animate-ui/components/buttons/button'
import { Input } from '@/components/ui/input'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import { createId } from '@/lib/create-id'
import { cn } from '@/lib/utils'
import { useLocale } from '@/shared/i18n'

interface ButtonsEditorProps {
  buttons: Array<MessageButton>
  onChange: (buttons: Array<MessageButton>) => void
}

const BUTTON_STYLES: Array<{
  style: ButtonStyle
  label: () => string
  colorClass: string
}> = [
  {
    style: 'none',
    label: () => t`Default`,
    colorClass: 'bg-muted-foreground/30',
  },
  { style: 'primary', label: () => t`Primary`, colorClass: 'bg-primary' },
  { style: 'success', label: () => t`Success`, colorClass: 'bg-green-500' },
  { style: 'danger', label: () => t`Danger`, colorClass: 'bg-destructive' },
]

const BUTTON_TYPES: Array<{
  type: ButtonType
  label: () => string
  hasValue: boolean
  placeholder?: () => string
}> = [
  {
    type: 'btnurl',
    label: () => t`URL button`,
    hasValue: true,
    placeholder: () => 'https://example.com',
  },
  {
    type: 'btnnote',
    label: () => t`Note button`,
    hasValue: true,
    placeholder: () => t`Note name`,
  },
  { type: 'btnrules', label: () => t`Rules button`, hasValue: false },
  { type: 'delmsg', label: () => t`Delete message button`, hasValue: false },
  { type: 'btnconnect', label: () => t`Connect button`, hasValue: false },
  {
    type: 'btnwelcomesecurity',
    label: () => t`Captcha button`,
    hasValue: false,
  },
  { type: 'btnsophieurl', label: () => t`Sophie DM button`, hasValue: false },
]

function ButtonItem({
  button,
  index,
  updateButton,
  removeButton,
}: {
  button: MessageButton
  index: number
  updateButton: (id: string, updates: Partial<MessageButton>) => void
  removeButton: (id: string) => void
}) {
  useLocale()
  const dragControls = useDragControls()
  const typeDef = BUTTON_TYPES.find((option) => option.type === button.type)
  const selectedStyle =
    BUTTON_STYLES.find((styleOption) => styleOption.style === button.style) ||
    BUTTON_STYLES[0]

  return (
    <Reorder.Item
      value={button}
      id={button.id}
      dragListener={false}
      dragControls={dragControls}
      className="relative"
    >
      <div className="flex flex-col gap-2 rounded-md border bg-background p-2 shadow-sm">
        <div className="flex items-start gap-2">
          <div
            className="pt-2 cursor-grab active:cursor-grabbing text-muted-foreground/50 hover:text-foreground"
            onPointerDown={(e) => dragControls.start(e)}
          >
            <IconGripVertical size={20} />
          </div>

          <div className="pt-2">
            <Button
              variant="ghost"
              size="icon"
              className={cn(
                'h-6 w-6',
                button.isSameRow ? 'text-blue-500' : 'text-muted-foreground',
              )}
              onClick={() =>
                updateButton(button.id, { isSameRow: !button.isSameRow })
              }
              title={button.isSameRow ? t`Same row as previous` : t`New row`}
              disabled={index === 0}
            >
              {button.isSameRow ? (
                <IconArrowRight size={16} />
              ) : (
                <IconCornerDownRight size={16} />
              )}
            </Button>
          </div>

          <div className="grid flex-1 grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-4">
            <Input
              value={button.text}
              onChange={(e) =>
                updateButton(button.id, { text: e.target.value })
              }
              placeholder={t`Button Text`}
              className="h-9"
            />

            <Select
              value={button.type}
              onValueChange={(val) =>
                updateButton(button.id, { type: val as ButtonType })
              }
            >
              <SelectTrigger className="h-9">
                <SelectValue>{typeDef?.label()}</SelectValue>
              </SelectTrigger>
              <SelectContent>
                {BUTTON_TYPES.map((option) => (
                  <SelectItem key={option.type} value={option.type}>
                    {option.label()}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>

            <Select
              value={button.style || 'none'}
              onValueChange={(val) =>
                updateButton(button.id, { style: val as ButtonStyle })
              }
            >
              <SelectTrigger className="h-9">
                <SelectValue>
                  <span className="flex items-center gap-2">
                    {selectedStyle?.label()}
                    <span
                      className={cn(
                        'size-2 rounded-full',
                        selectedStyle?.colorClass,
                      )}
                    />
                  </span>
                </SelectValue>
              </SelectTrigger>
              <SelectContent>
                {BUTTON_STYLES.map((s) => (
                  <SelectItem key={s.style} value={s.style}>
                    <span className="flex items-center gap-2">
                      {s.label()}
                      <span
                        className={cn('size-2 rounded-full', s.colorClass)}
                      />
                    </span>
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>

            {typeDef?.hasValue && (
              <Input
                value={button.value}
                onChange={(e) =>
                  updateButton(button.id, { value: e.target.value })
                }
                placeholder={typeDef.placeholder?.() ?? t`Value`}
                className="h-9"
              />
            )}
          </div>

          <Button
            variant="ghost"
            size="icon"
            aria-label={t`Remove button`}
            className="h-9 w-9 text-destructive hover:bg-destructive/10"
            onClick={() => removeButton(button.id)}
          >
            <IconTrash size={16} />
          </Button>
        </div>
      </div>
    </Reorder.Item>
  )
}

export function ButtonsEditor({ buttons, onChange }: ButtonsEditorProps) {
  useLocale()
  const addButton = () => {
    onChange([
      ...buttons,
      {
        id: createId(),
        text: '',
        type: 'btnurl',
        value: '',
        isSameRow: false,
        style: 'none',
      },
    ])
  }

  const updateButton = (id: string, updates: Partial<MessageButton>) => {
    onChange(buttons.map((b) => (b.id === id ? { ...b, ...updates } : b)))
  }

  const removeButton = (id: string) => {
    onChange(buttons.filter((b) => b.id !== id))
  }

  return (
    <div className="flex flex-col gap-3 border-t bg-muted/10 p-4">
      <div className="flex items-center justify-between">
        <h3 className="text-sm font-semibold text-muted-foreground">{t`Buttons`}</h3>
      </div>

      <div className="flex flex-col gap-2">
        <Reorder.Group
          axis="y"
          values={buttons}
          onReorder={onChange}
          className="flex flex-col gap-2"
        >
          {buttons.map((button, index) => (
            <ButtonItem
              key={button.id}
              button={button}
              index={index}
              updateButton={updateButton}
              removeButton={removeButton}
            />
          ))}
        </Reorder.Group>

        <Button
          onClick={addButton}
          variant="outline"
          size="sm"
          className="w-full border-dashed"
        >
          <IconPlus size={16} className="mr-2" />
          {t`Add Button`}
        </Button>
      </div>
    </div>
  )
}
