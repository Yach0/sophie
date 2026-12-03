import { useState } from 'react'
import { ModerationActionComponent } from './moderation-action'
import {
  ModerationCard,
  ModerationInfoCard,
  ModerationModuleHeader,
} from './shared'
import { Switch } from '@/components/animate-ui/components/base/switch'

type ReportAction =
  'notify_admins' | 'mute_user' | 'delete_message' | 'log_only'

interface ReportSettings {
  enabled: boolean
  action: ReportAction
  customMessage: string
}

interface ReportActionOption {
  id: ReportAction
  name: string
  description: string
  enabled: boolean
}

const reportActions: Array<ReportActionOption> = [
  {
    id: 'notify_admins',
    name: 'Notify All Admins',
    description: 'Send a notification to all group administrators',
    enabled: true,
  },
  {
    id: 'mute_user',
    name: 'Mute Reported User',
    description: 'Automatically mute user who was reported',
    enabled: false,
  },
  {
    id: 'delete_message',
    name: 'Delete Reported Message',
    description: 'Remove message that was reported',
    enabled: false,
  },
  {
    id: 'log_only',
    name: 'Log Only',
    description: 'Just log report without taking action',
    enabled: false,
  },
]

export function Reports() {
  const [settings, setSettings] = useState<ReportSettings>({
    enabled: true,
    action: 'notify_admins',
    customMessage: 'A user has been reported. Please review the situation.',
  })

  const handleSettingChange = <TKey extends keyof ReportSettings>(
    key: TKey,
    value: ReportSettings[TKey],
  ) => {
    setSettings((prev) => ({ ...prev, [key]: value }))
  }

  const getActionDescription = () => {
    switch (settings.action) {
      case 'notify_admins':
        return 'When a user reports something with /report, all administrators will be notified'
      case 'mute_user':
        return 'When a user reports something with /report, the reported user will be automatically muted'
      case 'delete_message':
        return 'When a user reports something with /report, the reported message will be deleted'
      case 'log_only':
        return 'When a user reports something with /report, it will only be logged for review'
      default:
        return ''
    }
  }

  return (
    <div className="space-y-6">
      <ModerationModuleHeader
        title="Reports"
        description="Handle user reports and configure moderation actions"
      />

      <ModerationCard>
        <div className="flex items-center justify-between">
          <div>
            <h3 className="font-medium text-foreground">
              Enable Report Handling
            </h3>
            <p className="mt-1 text-sm text-muted-foreground">
              When enabled, users can use /report command to report
              inappropriate content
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
          <h3 className="mb-4 font-medium text-foreground">Report Action</h3>

          <div className="space-y-3">
            {reportActions.map((action) => (
              <label
                key={action.id}
                htmlFor={`reportAction-${action.id}`}
                aria-label={action.name}
                className="flex cursor-pointer items-center justify-between border-b py-3 last:border-b-0"
              >
                <div>
                  <h4 className="font-medium text-foreground">{action.name}</h4>
                  <p className="text-sm text-muted-foreground">
                    {action.description}
                  </p>
                </div>
                <input
                  id={`reportAction-${action.id}`}
                  type="radio"
                  name="reportAction"
                  value={action.id}
                  checked={settings.action === action.id}
                  onChange={() => handleSettingChange('action', action.id)}
                  className="h-4 w-4 border-input bg-background text-primary focus:ring-2 focus:ring-primary/30"
                />
              </label>
            ))}
          </div>
        </ModerationCard>
      )}

      {settings.enabled && (
        <ModerationInfoCard title="Current Action">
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
                {getActionDescription()}
              </p>
            </div>
          </div>
        </ModerationInfoCard>
      )}

      {settings.enabled && (
        <ModerationCard>
          <label
            htmlFor="customMessage"
            className="mb-2 block font-medium text-foreground"
          >
            Admin Notification Message
          </label>
          <p className="mb-3 text-sm text-muted-foreground">
            This message will be sent to administrators when a report is filed
          </p>
          <textarea
            id="customMessage"
            value={settings.customMessage}
            onChange={(e) =>
              handleSettingChange('customMessage', e.target.value)
            }
            rows={3}
            className="w-full resize-none rounded-lg border bg-background px-3 py-2 text-foreground focus:ring-2 focus:ring-primary/30 focus:outline-none"
            placeholder="Enter message to send to admins..."
          />
        </ModerationCard>
      )}

      {/* Additional Actions */}
      {settings.enabled && (
        <ModerationActionComponent
          title="Additional Actions"
          description="Extra actions that can be taken alongside the main report action"
        />
      )}
    </div>
  )
}
