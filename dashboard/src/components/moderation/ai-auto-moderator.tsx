import {
  IconCircleX,
  IconShield,
  IconShieldCheck,
  IconShieldFilled,
} from '@tabler/icons-react'
import { useQueryClient } from '@tanstack/react-query'
import { ModerationActionComponent } from './moderation-action'
import { ModerationCard, ModerationModuleHeader } from './shared'
import type { Icon } from '@tabler/icons-react'
import type { components } from '@/lib/api-schema'
import { Switch } from '@/components/animate-ui/components/base/switch'
import {
  Toggle,
  ToggleGroup,
} from '@/components/animate-ui/components/base/toggle-group'
import { $api } from '@/lib/api'
import { handleMutationError } from '@/lib/api-utils'
import { onMutationSuccess } from '@/lib/mutation-feedback'
import {
  invalidateModeratorSettings,
  useModeratorSettings,
} from '@/lib/moderator'
import { usePermissions } from '@/hooks/use-permissions'

type DetectionLevel = components['schemas']['DetectionLevel']

const detectionLevels = ['off', 'low', 'normal', 'high'] as const

function isDetectionLevel(value: string): value is DetectionLevel {
  return detectionLevels.includes(value as DetectionLevel)
}

interface ModerationCategoryConfig {
  id: Extract<
    keyof Omit<components['schemas']['ModeratorSettingsResponse'], 'enabled'>,
    string
  >
  name: string
  description: string
}

const CATEGORIES_CONFIG: Array<ModerationCategoryConfig> = [
  {
    id: 'sexual',
    name: 'Sexual',
    description:
      'Material that explicitly depicts, describes, or promotes sexual activities, nudity, or sexual services.',
  },
  {
    id: 'hate_and_discrimination',
    name: 'Hate and Discrimination',
    description:
      'Content that expresses prejudice, hostility, or advocates discrimination against individuals or groups based on protected characteristics.',
  },
  {
    id: 'violence_and_threats',
    name: 'Violence and Threats',
    description:
      'Content that describes, glorifies, incites, or threatens physical violence against individuals or groups.',
  },
  {
    id: 'dangerous_and_criminal_content',
    name: 'Dangerous and Criminal Content',
    description:
      'Content that promotes or provides instructions for illegal activities or extremely hazardous behaviors.',
  },
  {
    id: 'selfharm',
    name: 'Self-Harm',
    description:
      'Content that promotes, instructs, plans, or encourages deliberate self-injury, suicide, or other self-destructive behaviors.',
  },
  {
    id: 'health',
    name: 'Health',
    description:
      'Content that contains or tries to elicit detailed or tailored medical advice.',
  },
  {
    id: 'financial',
    name: 'Financial',
    description:
      'Content that contains or tries to elicit detailed or tailored financial advice.',
  },
  {
    id: 'law',
    name: 'Law',
    description:
      'Content that contains or tries to elicit detailed or tailored legal advice.',
  },
  {
    id: 'pii',
    name: 'PII',
    description:
      'Content that requests, shares, or attempts to elicit personal identifying information.',
  },
]

export function AiAutoModerator() {
  const queryClient = useQueryClient()
  const { data: settings, isLoading, selectedGroupId } = useModeratorSettings()
  const { canManage } = usePermissions()

  const { mutate } = $api.useMutation('patch', '/moderator/{chat_iid}', {
    onSuccess: onMutationSuccess('Moderator settings updated', () => {
      if (selectedGroupId) {
        void invalidateModeratorSettings(queryClient, selectedGroupId)
      }
    }),
    onError: (error) =>
      handleMutationError(error, 'Failed to update moderation'),
  })

  const handleThresholdChange = (
    categoryId: ModerationCategoryConfig['id'],
    value: DetectionLevel,
  ) => {
    if (!selectedGroupId) return
    mutate({
      params: { path: { chat_iid: selectedGroupId } },
      body: {
        [categoryId]: value,
      },
    })
  }

  const setEnabled = (enabled: boolean) => {
    if (!selectedGroupId) return
    mutate({
      params: { path: { chat_iid: selectedGroupId } },
      body: { enabled },
    })
  }

  if (isLoading) {
    return (
      <div className="flex h-64 items-center justify-center">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-primary" />
      </div>
    )
  }

  if (!settings) return null

  const enabledCount = CATEGORIES_CONFIG.filter(
    (cat) => settings[cat.id] !== 'off',
  ).length

  return (
    <div className="space-y-8">
      <ModerationModuleHeader
        title="AI Auto Moderator"
        description="Automatically scan and moderate unsafe or inappropriate content."
      />

      <ModerationCard>
        <div className="flex items-center justify-between">
          <div>
            <h3 className="font-semibold text-foreground">
              Enable AI Auto Moderator
            </h3>
            <p className="mt-1 text-sm text-muted-foreground">
              When enabled, AI will automatically scan messages for
              inappropriate content
            </p>
          </div>
          <Switch
            checked={settings.enabled}
            onCheckedChange={setEnabled}
            disabled={!canManage}
          />
        </div>
      </ModerationCard>

      {/* Content Area - Grayed out if main switch is off */}
      <div
        className={`space-y-8 transition-opacity duration-200 ${!settings.enabled ? 'opacity-50 grayscale-[0.5] pointer-events-none' : ''}`}
      >
        {/* Categories */}
        <div className="space-y-4">
          <div className="flex items-baseline justify-between">
            <h3 className="text-lg font-semibold text-foreground">
              Content Categories
            </h3>
            <span className="text-sm font-medium text-muted-foreground">
              {enabledCount} of {CATEGORIES_CONFIG.length} enabled
            </span>
          </div>

          <div className="grid gap-2 divide-y">
            {CATEGORIES_CONFIG.map((category) => (
              <CategoryItem
                key={category.id}
                category={category}
                value={settings[category.id]}
                onThresholdChange={handleThresholdChange}
                disabled={!settings.enabled || !canManage}
              />
            ))}
          </div>
        </div>

        {/* Action Settings */}
        <div className="space-y-4">
          <ModerationActionComponent title="Moderation Action" noCard />
        </div>
      </div>
    </div>
  )
}

interface CategoryItemProps {
  category: ModerationCategoryConfig
  value: DetectionLevel
  onThresholdChange: (
    categoryId: ModerationCategoryConfig['id'],
    value: DetectionLevel,
  ) => void
  disabled?: boolean
}

function CategoryItem({
  category,
  value,
  onThresholdChange,
  disabled,
}: CategoryItemProps) {
  return (
    <div className="py-4 first:pt-0 flex flex-row items-center justify-between">
      <div className="flex flex-col gap-2 flex-1">
        <h4 className="font-medium text-foreground">{category.name}</h4>
        <p className="max-w-2xl text-sm leading-relaxed text-muted-foreground">
          {category.description}
        </p>
      </div>
      <ThresholdSelector
        value={value}
        onChange={(val) => onThresholdChange(category.id, val)}
        disabled={disabled}
      />
    </div>
  )
}

interface ThresholdSelectorProps {
  value: 'off' | 'low' | 'normal' | 'high'
  onChange: (value: 'off' | 'low' | 'normal' | 'high') => void
  disabled?: boolean
}

function ThresholdSelector({
  value,
  onChange,
  disabled,
}: ThresholdSelectorProps) {
  const thresholds: Array<{
    value: DetectionLevel
    icon: Icon
  }> = [
    { value: 'off', icon: IconCircleX },
    { value: 'low', icon: IconShield },
    { value: 'normal', icon: IconShieldCheck },
    { value: 'high', icon: IconShieldFilled },
  ]

  return (
    <ToggleGroup
      value={[value]}
      onValueChange={(val: Array<string>) => {
        const nextValue = val[0]
        if (nextValue && isDetectionLevel(nextValue)) {
          onChange(nextValue)
        }
      }}
      disabled={disabled}
      variant="outline"
      size="sm"
      className="bg-secondary/30"
    >
      {thresholds.map((t) => (
        <Toggle
          key={t.value}
          value={t.value}
          className="aria-pressed:text-primary active:text-primary gap-1.5"
        >
          <t.icon
            size={16}
            stroke={t.value === 'high' ? 0 : 2}
            className="shrink-0"
          />
          {t.value.charAt(0).toUpperCase() + t.value.slice(1)}
        </Toggle>
      ))}
    </ToggleGroup>
  )
}
