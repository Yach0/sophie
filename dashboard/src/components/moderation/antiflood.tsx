import { useState } from 'react'
import { ModerationActionComponent } from './moderation-action'
import {
  ModerationCard,
  ModerationInfoCard,
  ModerationModuleHeader,
} from './shared'
import { Switch } from '@/components/animate-ui/components/base/switch'

interface AntifloodSettings {
  enabled: boolean
  maxMessages: number
  timeWindow: number
  timeUnit: 'seconds' | 'minutes' | 'hours'
}

export function Antiflood() {
  const [settings, setSettings] = useState<AntifloodSettings>({
    enabled: true,
    maxMessages: 5,
    timeWindow: 3,
    timeUnit: 'minutes',
  })

  const handleSettingChange = <TKey extends keyof AntifloodSettings>(
    key: TKey,
    value: AntifloodSettings[TKey],
  ) => {
    setSettings((prev) => ({ ...prev, [key]: value }))
  }

  const formatTimeDescription = () => {
    const { maxMessages, timeWindow, timeUnit } = settings
    const timeUnitText = timeWindow === 1 ? timeUnit.slice(0, -1) : timeUnit
    return `Would enforce antiflood when more than ${maxMessages} messages are sent per ${timeWindow} ${timeUnitText}`
  }

  return (
    <div className="space-y-6">
      <ModerationModuleHeader
        title="Antiflood"
        description="Prevent spam and message flooding by limiting message frequency"
      />

      <ModerationInfoCard title="Current Settings">
        <div className="flex items-start gap-3">
          <div className="mt-0.5 text-primary">
            <svg
              className="w-5 h-5"
              fill="currentColor"
              viewBox="0 0 20 20"
              aria-hidden="true"
            >
              <path
                fillRule="evenodd"
                d="M18 10a8 8 0 11-16 0 8 8 0 0116 0zm-7-4a1 1 0 11-2 0 1 1 0 012 0zM9 9a1 1 0 000 2v3a1 1 0 001 1h1a1 1 0 100-2v-3a1 1 0 00-1-1H9z"
                clipRule="evenodd"
              />
            </svg>
          </div>
          <div>
            <p className="mt-1 text-sm text-muted-foreground">
              {formatTimeDescription()}
            </p>
          </div>
        </div>
      </ModerationInfoCard>

      <ModerationCard>
        <div className="flex items-center justify-between">
          <div>
            <h3 className="font-medium text-foreground">Enable Antiflood</h3>
            <p className="mt-1 text-sm text-muted-foreground">
              When enabled, users will be limited in how many messages they can
              send within a time period
            </p>
          </div>
          <Switch
            checked={settings.enabled}
            onCheckedChange={(checked) =>
              handleSettingChange('enabled', checked)
            }
          />
        </div>
      </ModerationCard>

      {settings.enabled && (
        <ModerationCard>
          <h3 className="mb-4 font-medium text-foreground">
            Flood Detection Settings
          </h3>

          <div className="space-y-6">
            {/* Max Messages */}
            <div>
              <label
                htmlFor="maxMessages"
                className="mb-2 block text-sm font-medium text-foreground"
              >
                Maximum Messages
              </label>
              <div className="flex items-center gap-3">
                <input
                  id="maxMessages"
                  type="number"
                  min="1"
                  max="100"
                  value={settings.maxMessages}
                  onChange={(e) =>
                    handleSettingChange(
                      'maxMessages',
                      parseInt(e.target.value) || 1,
                    )
                  }
                  className="w-20 rounded-lg border bg-background px-3 py-2 text-foreground focus:outline-none focus:ring-2 focus:ring-primary/30"
                />
                <span className="text-sm text-muted-foreground">
                  messages allowed in the time window
                </span>
              </div>
            </div>

            {/* Time Window */}
            <div>
              <label
                htmlFor="timeWindow"
                className="mb-2 block text-sm font-medium text-foreground"
              >
                Time Window
              </label>
              <div className="flex items-center gap-3">
                <input
                  id="timeWindow"
                  type="number"
                  min="1"
                  max="60"
                  value={settings.timeWindow}
                  onChange={(e) =>
                    handleSettingChange(
                      'timeWindow',
                      parseInt(e.target.value) || 1,
                    )
                  }
                  className="w-20 rounded-lg border bg-background px-3 py-2 text-foreground focus:outline-none focus:ring-2 focus:ring-primary/30"
                />
                <select
                  aria-label="Time unit"
                  value={settings.timeUnit}
                  onChange={(e) =>
                    handleSettingChange(
                      'timeUnit',
                      e.target.value as 'seconds' | 'minutes' | 'hours',
                    )
                  }
                  className="rounded-lg border bg-background px-3 py-2 text-foreground focus:outline-none focus:ring-2 focus:ring-primary/30"
                >
                  <option value="seconds">seconds</option>
                  <option value="minutes">minutes</option>
                  <option value="hours">hours</option>
                </select>
              </div>
            </div>
          </div>
        </ModerationCard>
      )}

      {/* Action Settings */}
      {settings.enabled && (
        <ModerationActionComponent
          title="Antiflood Action"
          description="What action should be taken when a user exceeds the message limit"
        />
      )}
    </div>
  )
}
