import { t } from 'ttag'
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/animate-ui/primitives/base/dialog'
import { Button } from '@/components/ui/button'
import { Label } from '@/components/ui/label'
import { SUPPORTED_LOCALES, useLocale } from '@/shared/i18n'
import { useTheme } from '@/shared/theme'

interface SettingsDialogProps {
  open: boolean
  onOpenChange: (open: boolean) => void
}

export function SettingsDialog({ open, onOpenChange }: SettingsDialogProps) {
  const { locale, setLocale } = useLocale()
  const { theme, setTheme } = useTheme()
  const languageNames = new Intl.DisplayNames([locale.replaceAll('_', '-')], {
    type: 'language',
  })

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>{t`Settings`}</DialogTitle>
        </DialogHeader>
        <div className="grid gap-4 py-4">
          <div className="grid gap-2">
            <Label htmlFor="settings-theme">{t`Theme`}</Label>
            <select
              id="settings-theme"
              className="rounded-md border bg-background p-2"
              value={theme}
              onChange={(event) => {
                const value = event.currentTarget.value
                if (value === 'light' || value === 'dark' || value === 'system')
                  setTheme(value)
              }}
            >
              <option value="system">{t`System`}</option>
              <option value="light">{t`Light`}</option>
              <option value="dark">{t`Dark`}</option>
            </select>
          </div>
          <div className="grid gap-2">
            <Label htmlFor="settings-language">{t`Language`}</Label>
            <select
              id="settings-language"
              className="rounded-md border bg-background p-2"
              value={locale}
              onChange={(event) => setLocale(event.currentTarget.value)}
            >
              {SUPPORTED_LOCALES.map((code) => (
                <option key={code} value={code}>
                  {languageNames.of(code.replaceAll('_', '-')) ?? code}
                </option>
              ))}
            </select>
          </div>
        </div>
        <DialogFooter>
          <Button onClick={() => onOpenChange(false)}>{t`Close`}</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
