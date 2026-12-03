import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import openapiFetch from 'openapi-fetch'
import openapiQuery from 'openapi-react-query'
import type { ReactNode } from 'react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { paths } from '@/lib/api-schema'
import { CatalogHeader } from './ai-catalog/catalog-page'
import { modelSchema, rolesFor } from './ai-catalog/catalog-forms'
import type { Meta, Model } from './ai-catalog/catalog-forms'
import { ImportExport } from './ai-catalog/import-export'
import { ModelEditor } from './ai-catalog/models'
import { ProviderEditor } from './ai-catalog/providers'
import { changedPriorities, Resolution } from './ai-catalog/resolution'
import { FeatureFlagsPage } from './feature-flags/feature-flags-page'

const transport = vi.hoisted(() =>
  vi.fn<(request: Request) => Promise<Response>>(),
)
vi.mock('@/shared/api/client', () => {
  const api = openapiFetch<paths>({
    baseUrl: 'http://localhost/api',
    fetch: transport,
  })
  return { api, $api: openapiQuery(api) }
})

const meta: Meta = {
  purposes: ['chatbot', 'summary'],
  modes: ['support', 'entertainment'],
  mode_purposes: {
    support: ['chatbot', 'summary'],
    entertainment: ['chatbot'],
  },
  provider_kinds: ['openrouter'],
  model_override_flags: {},
  service_tiers: ['flex'],
  reasoning_efforts: ['high'],
}
const provider = {
  kind: 'openrouter' as const,
  name: 'openrouter',
  base_url: null,
  api_key_masked: 'sk-…1234',
  has_key: true,
  enabled: true,
}
const baseModel: Model = {
  name: 'vendor/model',
  provider: provider.name,
  enabled: true,
  supports_reasoning: true,
  supports_images: true,
  api_name: null,
  extra_params: null,
  roles: [{ mode: 'support', purpose: 'chatbot' }],
}

function mount(child: ReactNode) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  })
  return render(
    <QueryClientProvider client={client}>{child}</QueryClientProvider>,
  )
}

function calls(method: string, suffix: string) {
  return transport.mock.calls
    .map(([request]) => request)
    .filter(
      (request) =>
        request.method === method &&
        new URL(request.url).pathname.endsWith(suffix),
    )
}

afterEach(() => {
  cleanup()
  transport.mockReset()
})

describe('AI catalog', () => {
  it('confirms closing a dirty provider editor with Escape and keeps the draft on cancel', async () => {
    const user = userEvent.setup()
    const close = vi.fn()
    mount(
      <ProviderEditor
        provider={provider}
        kinds={['openrouter']}
        onClose={close}
      />,
    )

    await user.type(
      screen.getByLabelText('Base URL (optional)'),
      'https://models.example',
    )
    await user.keyboard('{Escape}')
    const confirmation = await screen.findByRole('alertdialog', {
      name: 'Discard unsaved changes?',
    })
    expect(close).not.toHaveBeenCalled()
    await user.click(
      within(confirmation).getByRole('button', { name: 'Cancel' }),
    )
    expect(screen.getByLabelText('Base URL (optional)')).toHaveProperty(
      'value',
      'https://models.example',
    )
    await user.click(
      within(screen.getByRole('dialog')).getByRole('button', {
        name: 'Cancel',
      }),
    )
    const confirmDiscard = await screen.findByRole('alertdialog', {
      name: 'Discard unsaved changes?',
    })
    await user.click(
      within(confirmDiscard).getByRole('button', { name: 'Discard changes' }),
    )
    expect(close).toHaveBeenCalledOnce()
  })

  it('validates provider URLs and keeps the existing key when the edit is blank', async () => {
    transport.mockResolvedValue(Response.json(provider))
    const close = vi.fn()
    mount(
      <ProviderEditor
        provider={provider}
        kinds={['openrouter']}
        onClose={close}
      />,
    )

    expect(screen.getByLabelText<HTMLInputElement>('API key').value).toBe('')
    fireEvent.change(screen.getByLabelText('Base URL (optional)'), {
      target: { value: 'bad URL' },
    })
    fireEvent.click(screen.getByRole('button', { name: 'Save provider' }))
    expect(await screen.findByText('Enter an HTTP or HTTPS URL.')).toBeTruthy()
    expect(transport).not.toHaveBeenCalled()

    fireEvent.change(screen.getByLabelText('Base URL (optional)'), {
      target: { value: 'https://models.example/v1' },
    })
    fireEvent.click(screen.getByRole('button', { name: 'Save provider' }))
    await waitFor(() => expect(close).toHaveBeenCalledOnce())
    const request = calls('PUT', '/providers/openrouter')[0]
    expect(await request?.json()).toEqual({
      kind: 'openrouter',
      base_url: 'https://models.example/v1',
      enabled: true,
    })
  })

  it('validates model context and expands a role to every applicable mode', async () => {
    transport.mockResolvedValue(Response.json(baseModel))
    const close = vi.fn()
    mount(<ModelEditor providers={[provider]} meta={meta} onClose={close} />)

    fireEvent.change(screen.getByLabelText('Model name'), {
      target: { value: 'vendor/model' },
    })
    fireEvent.change(screen.getByLabelText('Context window (tokens)'), {
      target: { value: '123.4' },
    })
    fireEvent.click(screen.getByRole('button', { name: 'Save model' }))
    expect(
      await screen.findByText('Enter a positive whole number of tokens.'),
    ).toBeTruthy()
    expect(transport).not.toHaveBeenCalled()

    fireEvent.change(screen.getByLabelText('Context window (tokens)'), {
      target: { value: '4096' },
    })
    fireEvent.change(screen.getByLabelText('Mode'), { target: { value: '*' } })
    fireEvent.click(screen.getByRole('button', { name: 'Add role' }))
    fireEvent.click(screen.getByRole('button', { name: 'Save model' }))
    await waitFor(() => expect(close).toHaveBeenCalledOnce())
    expect(await calls('POST', '/models')[0]?.json()).toMatchObject({
      name: 'vendor/model',
      context_window_tokens: 4096,
      roles: [
        { mode: 'support', purpose: 'chatbot', priority: 0 },
        { mode: 'entertainment', purpose: 'chatbot', priority: 0 },
      ],
    })
    expect(rolesFor(meta, '*', 'summary')).toEqual([
      { mode: 'support', purpose: 'summary', priority: 0 },
    ])
    expect(
      modelSchema().shape.roles.safeParse([
        ...baseModel.roles,
        ...baseModel.roles,
      ]).success,
    ).toBe(false)
  })

  it('prefills the upstream ID, context, and image capability when editing a model', async () => {
    transport.mockResolvedValue(
      Response.json([
        {
          id: 'vendor/new',
          name: 'New upstream model',
          context_length: 4096,
          modalities: ['text'],
        },
      ]),
    )
    mount(
      <ModelEditor
        model={baseModel}
        providers={[provider]}
        meta={meta}
        onClose={vi.fn()}
      />,
    )

    fireEvent.click(screen.getByRole('button', { name: 'Browse models' }))
    const picker = await screen.findByRole('dialog', {
      name: 'Pick an upstream model',
    })
    fireEvent.click(
      await within(picker).findByRole('button', { name: 'Use model' }),
    )
    const editor = await screen.findByRole('dialog', {
      name: 'Edit model vendor/model',
    })
    expect(
      within(editor).getByLabelText<HTMLInputElement>('Model name').value,
    ).toBe('vendor/model')
    expect(
      within(editor).getByLabelText<HTMLInputElement>(
        'Upstream model ID (optional)',
      ).value,
    ).toBe('vendor/new')
    expect(
      within(editor).getByLabelText<HTMLInputElement>('Context window (tokens)')
        .value,
    ).toBe('4096')
    expect(
      within(editor)
        .getByRole('switch', { name: 'Images' })
        .getAttribute('aria-checked'),
    ).toBe('false')
    expect(calls('GET', '/providers/openrouter/models')).toHaveLength(1)
  })

  it('requires confirmation to replace models from a JSON export', async () => {
    transport.mockResolvedValue(
      Response.json({ models_created: 0, models_updated: 1, deleted: 2 }),
    )
    mount(<ImportExport />)
    const file = new File(
      [JSON.stringify({ schema_version: 1, models: [baseModel] })],
      'catalog.json',
      { type: 'application/json' },
    )
    fireEvent.change(screen.getByLabelText('Catalog JSON file'), {
      target: { files: [file] },
    })
    const editor = await screen.findByRole('dialog', { name: 'Import catalog' })
    expect(within(editor).getByText('This file contains 1 model.')).toBeTruthy()
    fireEvent.click(
      within(editor).getByRole('button', { name: 'Replace models' }),
    )
    const confirmation = await screen.findByRole('alertdialog', {
      name: 'Replace the catalog models?',
    })
    expect(transport).not.toHaveBeenCalled()

    fireEvent.click(
      within(confirmation).getByRole('button', { name: 'Replace models' }),
    )
    expect(await screen.findByText('Models deleted: 2')).toBeTruthy()
    const request = calls('POST', '/catalog/import')[0]
    expect(request && new URL(request.url).searchParams.get('replace')).toBe(
      'true',
    )
    expect(await request?.json()).toMatchObject({
      schema_version: 1,
      models: [baseModel],
    })
  })

  it('uses the reload endpoint and refreshes the snapshot status', async () => {
    let version = '1'
    transport.mockImplementation((request) => {
      if (request.method === 'POST') version = '2'
      return Promise.resolve(
        Response.json({ version, providers: 1, models: 2, roles: 3 }),
      )
    })
    mount(<CatalogHeader />)
    expect(await screen.findByText('Snapshot version 1')).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: 'Reload snapshot' }))
    expect(await screen.findByText('Snapshot version 2')).toBeTruthy()
    expect(calls('POST', '/catalog/reload')).toHaveLength(1)
    expect(calls('GET', '/catalog/status')).toHaveLength(2)
  })

  it('renders missing assignments and rewrites tied role priorities when reordered', async () => {
    const chain = [
      { model: baseModel.name, priority: 0, supports_images: true },
      { model: 'vendor/second', priority: 0, supports_images: false },
    ]
    const first = {
      ...baseModel,
      roles: [
        {
          mode: 'support',
          purpose: 'chatbot',
          service_tier: 'flex',
          reasoning_effort: 'high',
        },
        { mode: 'support', purpose: 'summary' },
      ],
    } satisfies Model
    const models = [first, { ...baseModel, name: 'vendor/second' }]
    transport.mockImplementation((request) =>
      Promise.resolve(
        Response.json(
          request.url.endsWith('/resolution')
            ? {
                modes: ['support'],
                purposes: ['chatbot', 'summary', 'image_generation'],
                per_mode: {
                  support: {
                    chatbot: { model: first.name, candidates: chain },
                    summary: { model: null },
                  },
                },
              }
            : [],
        ),
      ),
    )
    mount(<Resolution models={models} />)
    expect(await screen.findByText('Unassigned')).toBeTruthy()
    expect(
      screen.getByLabelText('Purpose unavailable for this mode'),
    ).toBeTruthy()
    expect(screen.getByText('Tier: flex · Effort: high')).toBeTruthy()
    expect(
      changedPriorities(models, {
        mode: 'support',
        purpose: 'chatbot',
        chain,
        from: 1,
        to: 0,
      }),
    ).toEqual([
      {
        name: first.name,
        roles: [{ ...first.roles[0], priority: 1 }, first.roles[1]],
      },
    ])
  })
})

const flagDefinition = {
  name: 'example_flag',
  value: false,
  default: false,
  value_kind: 'plain',
  allowed_values: null,
  overridden: false,
}
const sampleRollout = {
  feature: flagDefinition.name,
  value: true,
  current_percentage: 0,
  start_percentage: 0,
  target_percentage: 100,
  duration_days: 7,
  started_at: '2026-12-03T10:00:00Z',
}

describe('feature flags', () => {
  it('updates global booleans inline, starts a timed ramp, and bumps its current percentage', async () => {
    let flag = flagDefinition
    let rollout: typeof sampleRollout | undefined
    const updates: Array<{ method: string; body: unknown }> = []
    transport.mockImplementation(async (request) => {
      const url = new URL(request.url)
      if (request.method !== 'GET') {
        const body = (await request.json()) as {
          value: boolean
          percentage?: number
        }
        updates.push({ method: request.method, body })
        if (url.pathname.endsWith('/bump')) {
          rollout = {
            ...sampleRollout,
            current_percentage: body.percentage ?? 0,
          }
          return Response.json(rollout)
        }
        if (url.pathname.endsWith('/rollout')) {
          rollout = sampleRollout
          return Response.json(rollout)
        }
        flag = { ...flag, value: body.value, overridden: true }
        return Response.json(flag)
      }
      return Response.json(
        url.pathname.endsWith('/rollouts')
          ? rollout
            ? [rollout]
            : []
          : [flag],
      )
    })
    mount(<FeatureFlagsPage />)
    fireEvent.click(
      await screen.findByRole('switch', { name: 'Value for example_flag' }),
    )
    expect(await screen.findByText('Overridden')).toBeTruthy()

    fireEvent.click(screen.getByRole('button', { name: /^Rollout$/ }))
    const editor = await screen.findByRole('dialog', {
      name: 'Rollout for example_flag',
    })
    fireEvent.change(within(editor).getByLabelText('Schedule'), {
      target: { value: 'timed' },
    })
    fireEvent.change(within(editor).getByLabelText('Days to reach 100%'), {
      target: { value: '7' },
    })
    fireEvent.click(
      within(editor).getByRole('switch', { name: 'Rollout value' }),
    )
    fireEvent.click(
      within(editor).getByRole('button', { name: 'Start rollout' }),
    )
    fireEvent.click(await screen.findByRole('button', { name: 'Edit rollout' }))
    const activeEditor = await screen.findByRole('dialog', {
      name: 'Rollout for example_flag',
    })
    fireEvent.change(
      within(activeEditor).getByLabelText('Percentage points to add'),
      { target: { value: '15' } },
    )
    fireEvent.click(
      within(activeEditor).getByRole('button', { name: 'Bump percentage' }),
    )
    expect(await within(activeEditor).findByText('15% active')).toBeTruthy()
    expect(updates).toEqual([
      { method: 'PUT', body: { value: true } },
      { method: 'PUT', body: { value: true, days: 7 } },
      { method: 'POST', body: { percentage: 15 } },
    ])
  })

  it('filters chat overrides by Telegram ID and saves the selected chat override', async () => {
    let override:
      | {
          chat_tid: number
          chat_title: string
          value: boolean
          source: string
          feature: string
        }
      | undefined
    transport.mockImplementation(async (request) => {
      const url = new URL(request.url)
      if (request.method === 'PUT') {
        const body = (await request.json()) as { value: boolean }
        override = {
          chat_tid: -10012345,
          chat_title: 'Sophie chat',
          feature: 'example_flag',
          value: body.value,
          source: 'manual',
        }
        return Response.json(override)
      }
      if (url.pathname.endsWith('/chat-overrides'))
        return Response.json(override ? [override] : [])
      return Response.json(
        url.pathname.endsWith('/rollouts') ? [] : [flagDefinition],
      )
    })
    mount(<FeatureFlagsPage />)
    fireEvent.click(await screen.findByRole('tab', { name: 'Chat overrides' }))
    fireEvent.change(screen.getByLabelText('Telegram chat ID'), {
      target: { value: '-10012345' },
    })
    fireEvent.click(screen.getByRole('button', { name: 'Load chat' }))
    await waitFor(() =>
      expect(
        calls('GET', '/chat-overrides').some(
          (request) =>
            new URL(request.url).searchParams.get('chat_tid') === '-10012345',
        ),
      ).toBe(true),
    )

    fireEvent.click(screen.getByRole('button', { name: 'Add chat override' }))
    const editor = await screen.findByRole('dialog', {
      name: 'Set chat override',
    })
    expect(
      within(editor).getByLabelText<HTMLInputElement>('Telegram chat ID').value,
    ).toBe('-10012345')
    fireEvent.click(
      within(editor).getByRole('switch', { name: 'Override value' }),
    )
    fireEvent.click(
      within(editor).getByRole('button', { name: 'Save override' }),
    )
    expect(await screen.findByText('Sophie chat')).toBeTruthy()
    expect(calls('PUT', '/example_flag/chat/-10012345')).toHaveLength(1)
    expect(override?.value).toBe(true)
  })
})
