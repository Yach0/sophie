import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import type * as Router from '@tanstack/react-router'
import {
  act,
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from '@testing-library/react'
import type { ReactElement } from 'react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type * as TelegramEditor from '@/components/telegram-editor'
import type { TelegramMarkdownEditorProps } from '@/components/telegram-editor'
import type { components } from '@/lib/api-schema'
import { AiModerator } from './ai-moderator/ai-moderator'
import { Antiflood } from './antiflood/antiflood'
import { Filters } from './filters/filters'
import { Locks } from './locks/locks'
import { Rules } from './rules/rules'
import { Warns } from './warns/warns'

const { api, useBlocker, toast } = vi.hoisted(() => ({
  api: {
    GET: vi.fn(),
    POST: vi.fn(),
    PUT: vi.fn(),
    PATCH: vi.fn(),
    DELETE: vi.fn(),
  },
  useBlocker:
    vi.fn<
      (options: {
        shouldBlockFn: () => boolean
        enableBeforeUnload: boolean
        withResolver: boolean
      }) => { status: 'idle' }
    >(),
  toast: { success: vi.fn(), error: vi.fn() },
}))

vi.mock('@/shared/api/client', async () => {
  const [{ default: createQueryClient }, { default: createClient }] =
    await Promise.all([import('openapi-react-query'), import('openapi-fetch')])
  const client = Object.assign(createClient(), api)
  return { api: client, $api: createQueryClient(client) }
})
vi.mock('@tanstack/react-router', async (importOriginal) => ({
  ...(await importOriginal<typeof Router>()),
  useBlocker,
}))
vi.mock('sonner', () => ({ toast }))
vi.mock('@/components/telegram-editor', async (importOriginal) => ({
  ...(await importOriginal<typeof TelegramEditor>()),
  TelegramMarkdownEditor: ({
    value,
    readOnly,
    onChange,
  }: TelegramMarkdownEditorProps) => (
    <textarea
      aria-label="Rule content"
      readOnly={readOnly}
      value={value}
      onChange={(event) => onChange?.(event.target.value)}
    />
  ),
}))
vi.mock('@/components/chat-bubble', () => ({
  ChatBubble: ({ content }: { content: string }) => <output>{content}</output>,
}))

const chatIid = 'chat-1'
const chatPath = { params: { path: { chat_iid: chatIid } } }
const rulesPath = '/v1/chats/{chat_iid}/rules'
const floodPath = '/v1/chats/{chat_iid}/antiflood'
const moderatorPath = '/v1/chats/{chat_iid}/moderator'
const locksPath = '/v1/chats/{chat_iid}/locks'
const filtersPath = '/v1/chats/{chat_iid}/filters'
const filterPath = '/v1/chats/{chat_iid}/filters/{filter_id}'
const warnsPath = '/v1/chats/{chat_iid}/warns/settings'
const userWarnsPath = '/v1/chats/{chat_iid}/users/{user_tid}/warns'
const defaultFlood = {
  chat_iid: chatIid,
  chat_tid: -123,
  enabled: false,
  message_count: 5,
  actions: [],
}
const defaultWarns = {
  max_warns: 3,
  expiration_seconds: 3600,
  on_each_warn_actions: [],
  on_max_warn_actions: [],
}

const floodAction = {
  name: 'mute_user',
  title: 'Mute user',
  icon: '',
  as_filter: true,
  as_button: false,
  as_flood: true,
} satisfies components['schemas']['ActionInfo']
const filterCatalog = {
  actions: [
    {
      name: 'ai_text',
      title: 'Reply with AI',
      icon: '',
      as_filter: true,
      as_button: false,
      as_flood: false,
      allow_warns: true,
      has_interactive_setup: true,
      data_schema: {
        properties: { prompt: { type: 'string' } },
        required: ['prompt'],
      },
      default_data: { prompt: 'Summarize the message.' },
    },
  ],
  limits: { max_actions_per_filter: 3, max_ai_filters_per_chat: 2 },
} satisfies components['schemas']['FilterActionsCatalogResponse']

function ok<Data>(data: Data) {
  return { data, response: new Response() }
}

function failure(status: number, message: string) {
  return { error: { message }, response: new Response(null, { status }) }
}

function noContent() {
  return { response: new Response(null, { status: 204 }) }
}

function arrangeGet(responses: Record<string, unknown>) {
  api.GET.mockImplementation((path: string) => {
    if (!Object.hasOwn(responses, path))
      throw new Error('Unexpected request: ' + path)
    return Promise.resolve(responses[path])
  })
}

function mount(page: ReactElement) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  })
  return {
    ...render(
      <QueryClientProvider client={client}>{page}</QueryClientProvider>,
    ),
    client,
  }
}

function button(name: string) {
  return screen.getByRole<HTMLButtonElement>('button', { name })
}

async function confirm(name: string) {
  const dialog = await screen.findByRole('alertdialog')
  fireEvent.click(within(dialog).getByRole('button', { name }))
}

function isDirty() {
  return useBlocker.mock.lastCall?.[0].shouldBlockFn()
}

afterEach(() => {
  cleanup()
  vi.resetAllMocks()
  useBlocker.mockReturnValue({ status: 'idle' })
})

useBlocker.mockReturnValue({ status: 'idle' })

describe('Rules', () => {
  it('previews and saves edits and clears only after confirmation', async () => {
    arrangeGet({ [rulesPath]: ok({ text: 'Be kind.', preview: false }) })
    api.PUT.mockResolvedValueOnce(
      ok({ text: 'Be considerate.', preview: false }),
    ).mockResolvedValueOnce(ok({}))
    mount(<Rules chatIid={chatIid} canEdit />)

    const editor = await screen.findByRole('textbox', { name: 'Rule content' })
    expect(isDirty()).toBe(false)
    fireEvent.change(editor, { target: { value: '<p>Be considerate.</p>' } })
    expect(screen.getByRole('status').textContent).toBe('Be considerate.')
    expect(isDirty()).toBe(true)
    fireEvent.click(button('Save rules'))
    await waitFor(() => expect(button('Save rules').disabled).toBe(true))
    expect(api.PUT).toHaveBeenNthCalledWith(1, rulesPath, {
      ...chatPath,
      body: expect.objectContaining({
        text: 'Be considerate.',
        preview: false,
        parse_mode: 'html',
      }),
    })
    await waitFor(() => expect(isDirty()).toBe(false))

    fireEvent.click(button('Clear rules'))
    expect(api.PUT).toHaveBeenCalledTimes(1)
    await confirm('Clear rules')
    await screen.findByText('No rule message to preview.')
    expect(api.PUT).toHaveBeenNthCalledWith(2, rulesPath, {
      ...chatPath,
      body: {},
    })
  })

  it('preserves album attachments when updating the link preview setting', async () => {
    const rules = {
      text: 'Be kind.',
      preview: false,
      file: null,
      files: [
        { type: 'photo', id: 'photo-1' },
        { type: 'photo', id: 'photo-2' },
      ],
    }
    arrangeGet({ [rulesPath]: ok(rules) })
    api.PUT.mockResolvedValue(ok({ ...rules, preview: true }))
    mount(<Rules chatIid={chatIid} canEdit />)

    fireEvent.click(
      await screen.findByRole('checkbox', { name: 'Enable link previews' }),
    )
    fireEvent.click(button('Save rules'))
    await waitFor(() =>
      expect(api.PUT).toHaveBeenCalledWith(rulesPath, {
        ...chatPath,
        body: expect.objectContaining({
          text: rules.text,
          files: rules.files,
          preview: true,
        }),
      }),
    )
    expect(api.PUT.mock.lastCall?.[1].body).not.toHaveProperty('file')
  })

  it('disables the editor and write actions without Change Info permission', async () => {
    arrangeGet({ [rulesPath]: ok({ text: 'Be kind.' }) })
    mount(<Rules chatIid={chatIid} canEdit={false} />)

    const editor = await screen.findByRole<HTMLTextAreaElement>('textbox', {
      name: 'Rule content',
    })
    expect(editor.readOnly).toBe(true)
    expect(button('Clear rules').disabled).toBe(true)
    expect(button('Save rules').disabled).toBe(true)
    expect(screen.getByText(/Read-only access.*Change Info/)).toBeTruthy()
    expect(api.PUT).not.toHaveBeenCalled()
  })
})

describe('Antiflood', () => {
  it('rejects invalid limits, tracks dirty state, and submits the selected action duration', async () => {
    arrangeGet({
      [floodPath]: ok(defaultFlood),
      '/v1/catalog/actions/flood': ok({ actions: [floodAction] }),
    })
    api.PUT.mockResolvedValue(
      ok({
        ...defaultFlood,
        message_count: 9,
        actions: [{ name: 'mute_user', data: { mute_duration: 'PT2M' } }],
      }),
    )
    mount(<Antiflood chatIid={chatIid} canEdit />)

    const limit = await screen.findByRole('spinbutton', {
      name: 'Message limit',
    })
    expect(isDirty()).toBe(false)
    fireEvent.change(limit, { target: { value: '101' } })
    expect(isDirty()).toBe(true)
    fireEvent.click(button('Save settings'))
    expect(await screen.findByRole('alert')).toHaveProperty(
      'textContent',
      'Enter a message limit from 1 to 100.',
    )
    expect(api.PUT).not.toHaveBeenCalled()
    fireEvent.change(limit, { target: { value: '5' } })
    expect(isDirty()).toBe(false)
    fireEvent.change(limit, { target: { value: '9' } })
    fireEvent.change(screen.getByRole('combobox', { name: 'Flood action' }), {
      target: { value: 'mute_user' },
    })
    fireEvent.change(screen.getByRole('textbox', { name: /Duration/ }), {
      target: { value: '120' },
    })
    fireEvent.click(button('Save settings'))
    await waitFor(() =>
      expect(api.PUT).toHaveBeenCalledWith(floodPath, {
        ...chatPath,
        body: {
          enabled: false,
          message_count: 9,
          actions: [{ name: 'mute_user', data: { mute_duration: 120 } }],
        },
      }),
    )
    await waitFor(() => expect(isDirty()).toBe(false))

    api.DELETE.mockResolvedValue(noContent())
    fireEvent.click(button('Reset antiflood'))
    expect(api.DELETE).not.toHaveBeenCalled()
    await confirm('Reset antiflood')
    await waitFor(() => expect(limit).toHaveProperty('value', '5'))
    expect(api.DELETE).toHaveBeenCalledWith(floodPath, chatPath)
  })

  it('shows the read-only guard without querying restricted settings', () => {
    mount(<Antiflood chatIid={chatIid} canEdit={false} />)
    expect(screen.getByText(/Read-only access.*Restrict Members/)).toBeTruthy()
    expect(api.GET).not.toHaveBeenCalled()
    expect(screen.queryByRole('button', { name: 'Save settings' })).toBeNull()
  })
})

describe('AI Auto-Moderator', () => {
  it('updates the enabled switch and sensitivity through PATCH', async () => {
    const settings = {
      enabled: false,
      dangerous_and_criminal_content: 'off',
      financial: 'off',
      hate_and_discrimination: 'off',
      health: 'off',
      law: 'off',
      pii: 'off',
      selfharm: 'off',
      sexual: 'off',
      violence_and_threats: 'off',
    }
    arrangeGet({ [moderatorPath]: ok(settings) })
    api.PATCH.mockResolvedValueOnce(
      ok({ ...settings, enabled: true }),
    ).mockResolvedValueOnce(ok({ ...settings, enabled: true, pii: 'high' }))
    mount(<AiModerator chatIid={chatIid} canEdit />)

    const toggle = await screen.findByRole('switch', {
      name: 'Enable AI auto-moderation',
    })
    fireEvent.click(toggle)
    await waitFor(() =>
      expect(toggle.getAttribute('aria-checked')).toBe('true'),
    )
    expect(api.PATCH).toHaveBeenNthCalledWith(1, moderatorPath, {
      ...chatPath,
      body: { enabled: true },
    })
    fireEvent.change(
      screen.getByRole('combobox', { name: 'Personal information' }),
      { target: { value: 'high' } },
    )
    await waitFor(() =>
      expect(api.PATCH).toHaveBeenNthCalledWith(2, moderatorPath, {
        ...chatPath,
        body: { pii: 'high' },
      }),
    )
  })

  it('blocks settings without Restrict Members permission', () => {
    mount(<AiModerator chatIid={chatIid} canEdit={false} />)
    expect(screen.getByText(/Read-only access.*Restrict Members/)).toBeTruthy()
    expect(screen.queryByRole('switch')).toBeNull()
    expect(api.GET).not.toHaveBeenCalled()
  })
})

const lockable = {
  content_types: [{ type: 'photo', description: 'Photo messages' }],
  entity_types: [],
  forward_types: [],
  special_types: [],
  sticker_types: [],
  text_pattern_types: [],
  supported_languages: {},
}

describe('Locks', () => {
  it('reflects a toggle before saving and rolls back an unsuccessful save', async () => {
    arrangeGet({
      [locksPath]: ok({ locked: [] }),
      '/v1/catalog/lockable': ok(lockable),
    })
    let finish!: (result: ReturnType<typeof failure>) => void
    api.PUT.mockReturnValue(
      new Promise((resolve) => {
        finish = resolve
      }),
    )
    mount(<Locks chatIid={chatIid} canEdit />)

    const toggle = await screen.findByRole('switch', { name: 'photo' })
    fireEvent.click(toggle)
    await waitFor(() =>
      expect(toggle.getAttribute('aria-checked')).toBe('true'),
    )
    expect(api.PUT).toHaveBeenCalledWith(locksPath, {
      ...chatPath,
      body: { locked: ['photo'] },
    })
    act(() => finish(failure(422, 'Lock conflict')))
    await waitFor(() =>
      expect(toggle.getAttribute('aria-checked')).toBe('false'),
    )
    expect(toast.error).toHaveBeenCalledWith('Lock conflict')
  })

  it('lists locks but disables changes without Change Info permission', async () => {
    arrangeGet({
      [locksPath]: ok({ locked: ['photo'] }),
      '/v1/catalog/lockable': ok(lockable),
    })
    mount(<Locks chatIid={chatIid} canEdit={false} />)

    const toggle = await screen.findByRole('switch', { name: 'photo' })
    expect(toggle.getAttribute('aria-checked')).toBe('true')
    expect(
      toggle.hasAttribute('disabled') ||
        toggle.getAttribute('aria-disabled') === 'true',
    ).toBe(true)
    expect(button('Unlock all').disabled).toBe(true)
    expect(screen.getByText(/Read-only access.*Change Info/)).toBeTruthy()
  })
})

describe('Filters', () => {
  it.each([filtersPath, '/v1/catalog/filter-actions'])(
    'keeps the mounted filter draft when a background refetch of %s returns 503',
    async (failingPath) => {
      const responses = {
        [filtersPath]: ok({ filters: [] }),
        '/v1/catalog/filter-actions': ok(filterCatalog),
      }
      arrangeGet(responses)
      const { client } = mount(<Filters chatIid={chatIid} canEdit />)
      await waitFor(() => expect(button('Create filter').disabled).toBe(false))
      fireEvent.click(button('Create filter'))
      const trigger = screen.getByRole<HTMLInputElement>('textbox', {
        name: 'Trigger keyword',
      })
      fireEvent.change(trigger, { target: { value: 'draft trigger' } })
      fireEvent.click(button('Add action'))
      const prompt = screen.getByRole('textbox', { name: /Prompt/ })
      fireEvent.change(prompt, { target: { value: 'draft prompt' } })

      arrangeGet({ ...responses, [failingPath]: failure(503, 'Unavailable') })
      await act(() =>
        client.invalidateQueries({ queryKey: ['get', failingPath] }),
      )
      expect(
        await screen.findByText(
          'Filters are disabled or unavailable for this chat.',
        ),
      ).toBeTruthy()
      expect(screen.getByRole('textbox', { name: 'Trigger keyword' })).toBe(
        trigger,
      )
      expect(trigger.value).toBe('draft trigger')
      expect(prompt).toHaveProperty('value', 'draft prompt')
      expect(button('Create filter').disabled).toBe(true)
      if (trigger.form) fireEvent.submit(trigger.form)
      expect(api.POST).not.toHaveBeenCalled()

      arrangeGet(responses)
      fireEvent.click(button('Retry'))
      await waitFor(() => expect(button('Create filter').disabled).toBe(false))
      expect(trigger.value).toBe('draft trigger')
      expect(prompt).toHaveProperty('value', 'draft prompt')
    },
  )

  it('lists, creates, edits, and deletes filters using the catalog schema and defaults', async () => {
    const existing = {
      handler: 'existing filter',
      id: 'existing',
      version: 2,
      actions: [],
    }
    const created = {
      handler: 'new filter',
      id: 'new',
      version: 2,
      actions: [
        { name: 'ai_text', data: { prompt: 'Summarize the message.' } },
      ],
    }
    const edited = { ...created, handler: 'updated filter' }
    arrangeGet({
      [filtersPath]: ok({ filters: [existing] }),
      [filterPath]: ok(created),
      '/v1/catalog/filter-actions': ok(filterCatalog),
    })
    api.POST.mockResolvedValue(ok(created))
    api.PATCH.mockResolvedValue(ok(edited))
    api.DELETE.mockResolvedValue(noContent())
    mount(<Filters chatIid={chatIid} canEdit />)

    await screen.findByText('existing filter')
    await waitFor(() => expect(button('Create filter').disabled).toBe(false))
    fireEvent.click(button('Create filter'))
    fireEvent.change(screen.getByRole('textbox', { name: 'Trigger keyword' }), {
      target: { value: ' new filter ' },
    })
    fireEvent.click(button('Add action'))
    expect(screen.getByRole('textbox', { name: /Prompt/ })).toHaveProperty(
      'value',
      'Summarize the message.',
    )
    fireEvent.click(button('Create filter'))
    const saved = await screen.findByText('new filter')
    expect(api.POST).toHaveBeenCalledWith(filtersPath, {
      ...chatPath,
      body: { handler: created.handler, actions: created.actions },
    })

    fireEvent.click(
      within(saved.closest('li') as HTMLElement).getByRole('button', {
        name: 'Edit',
      }),
    )
    const trigger = await screen.findByRole('textbox', {
      name: 'Trigger keyword',
    })
    await waitFor(() =>
      expect(api.GET).toHaveBeenCalledWith(
        filterPath,
        expect.objectContaining({
          params: { path: { chat_iid: chatIid, filter_id: 'new' } },
        }),
      ),
    )
    fireEvent.change(trigger, { target: { value: 'updated filter' } })
    fireEvent.click(button('Save filter'))
    const updated = await screen.findByText('updated filter')
    expect(api.PATCH).toHaveBeenCalledWith(filterPath, {
      params: { path: { chat_iid: chatIid, filter_id: 'new' } },
      body: { handler: edited.handler, actions: created.actions },
    })

    fireEvent.click(
      within(updated.closest('li') as HTMLElement).getByRole('button', {
        name: 'Delete',
      }),
    )
    expect(api.DELETE).not.toHaveBeenCalled()
    await confirm('Delete filter')
    await waitFor(() => expect(screen.queryByText('updated filter')).toBeNull())
    expect(api.DELETE).toHaveBeenCalledWith(filterPath, {
      params: { path: { chat_iid: chatIid, filter_id: 'new' } },
    })
  })

  it.each([403, 404, 503])(
    'explains unavailable filters on HTTP %s',
    async (status) => {
      arrangeGet({
        [filtersPath]: failure(status, 'Filters feature is disabled'),
        '/v1/catalog/filter-actions': ok(filterCatalog),
      })
      mount(<Filters chatIid={chatIid} canEdit />)
      expect(
        await screen.findByText(
          'Filters are disabled or unavailable for this chat.',
        ),
      ).toBeTruthy()
      expect(screen.queryByRole('button', { name: 'Create filter' })).toBeNull()
    },
  )
})

describe('Warns', () => {
  it('keeps warning settings editable when the filters catalog is disabled', async () => {
    arrangeGet({
      [warnsPath]: ok(defaultWarns),
      '/v1/catalog/filter-actions': failure(503, 'Filters feature is disabled'),
      '/v1/catalog/actions': ok({ actions: [floodAction] }),
    })
    api.PATCH.mockResolvedValue(
      ok({
        ...defaultWarns,
        on_max_warn_actions: [
          { name: 'mute_user', data: { mute_duration: null } },
        ],
      }),
    )
    mount(<Warns chatIid={chatIid} canEdit />)
    const limit = await screen.findByRole('group', {
      name: 'At the warning limit',
    })
    fireEvent.click(within(limit).getByRole('button', { name: 'Add action' }))
    expect(
      within(limit).getByRole('combobox', { name: 'Action 1' }),
    ).toHaveProperty('value', 'mute_user')
    fireEvent.click(button('Save settings'))
    await waitFor(() =>
      expect(api.PATCH).toHaveBeenCalledWith(warnsPath, {
        ...chatPath,
        body: expect.objectContaining({
          on_max_warn_actions: [
            { name: 'mute_user', data: { mute_duration: null } },
          ],
        }),
      }),
    )
  })

  it('updates warning settings and looks up and deletes a user warning', async () => {
    arrangeGet({
      [warnsPath]: ok(defaultWarns),
      [userWarnsPath]: ok([
        {
          id: 'warn-1',
          user_id: 12345,
          reason: 'Posting spam',
          date: '2026-01-02T03:04:05Z',
        },
      ]),
      '/v1/catalog/filter-actions': ok(filterCatalog),
    })
    api.PATCH.mockResolvedValue(
      ok({ ...defaultWarns, max_warns: 5, expiration_seconds: null }),
    )
    api.DELETE.mockResolvedValue(noContent())
    mount(<Warns chatIid={chatIid} canEdit />)

    fireEvent.change(
      await screen.findByRole('spinbutton', { name: 'Warning limit' }),
      { target: { value: '5' } },
    )
    fireEvent.change(
      screen.getByRole('spinbutton', { name: /Expiration in seconds/ }),
      { target: { value: '' } },
    )
    expect(isDirty()).toBe(true)
    fireEvent.click(button('Save settings'))
    await waitFor(() =>
      expect(api.PATCH).toHaveBeenCalledWith(warnsPath, {
        ...chatPath,
        body: expect.objectContaining({
          max_warns: 5,
          expiration_seconds: null,
        }),
      }),
    )
    await waitFor(() => expect(isDirty()).toBe(false))

    fireEvent.change(
      screen.getByRole('textbox', { name: 'Telegram user ID' }),
      { target: { value: '12345' } },
    )
    fireEvent.click(button('Look up warnings'))
    await screen.findByText('Posting spam')
    expect(api.GET).toHaveBeenCalledWith(
      userWarnsPath,
      expect.objectContaining({
        params: { path: { chat_iid: chatIid, user_tid: 12345 } },
      }),
    )
    fireEvent.click(button('Delete'))
    expect(api.DELETE).not.toHaveBeenCalled()
    await confirm('Delete warning')
    await screen.findByText('This user has no active warnings.')
    expect(api.DELETE).toHaveBeenCalledWith(
      '/v1/chats/{chat_iid}/warns/{warn_iid}',
      { params: { path: { chat_iid: chatIid, warn_iid: 'warn-1' } } },
    )
  })
})
