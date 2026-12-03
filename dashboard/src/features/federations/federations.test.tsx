import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import {
  createMemoryHistory,
  createRootRoute,
  createRoute,
  createRouter,
  RouterProvider,
} from '@tanstack/react-router'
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
import { afterEach, expect, it, vi } from 'vitest'
import type { paths } from '@/lib/api-schema'
import { FederationBans } from './bans'
import { FederationDetail } from './federation-detail'
import { FederationTextEditor } from './federation-ui'
import { FederationsList } from './federations-list'
import { z } from 'zod'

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

function mount(child: ReactNode) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  })
  return render(
    <QueryClientProvider client={client}>{child}</QueryClientProvider>,
  )
}

afterEach(() => {
  cleanup()
  transport.mockReset()
  vi.restoreAllMocks()
})

const federation = {
  fed_id: 'fed-one',
  fed_name: 'First federation',
  creator_iid: 'owner',
  log_chat_iid: null,
}
const buildBan = (userId: number) => ({
  ban_iid: String(userId),
  user_id: userId,
  by: 123,
  time: '2026-12-03T00:00:00Z',
  reason: 'Spam',
  origin_fed: null,
  banned_chats: [],
})

it.each(['Cancel', 'backdrop'])(
  'asks before closing a dirty federation form via %s',
  async (dismissal) => {
    const user = userEvent.setup()
    const close = vi.fn()
    const save = vi.fn()
    mount(
      <FederationTextEditor
        title="Rename federation"
        label="Name"
        initial="First federation"
        submitLabel="Save"
        schema={z.string().min(1)}
        onSave={save}
        onClose={close}
      />,
    )
    const editor = screen.getByRole('dialog', { name: 'Rename federation' })
    fireEvent.change(within(editor).getByLabelText('Name'), {
      target: { value: 'Edited federation' },
    })
    const closeTarget =
      dismissal === 'Cancel'
        ? within(editor).getByRole('button', { name: 'Cancel' })
        : document.querySelector<HTMLElement>(
            '[data-slot="editor-dialog-backdrop"]',
          )
    if (!closeTarget) throw new Error('Editor backdrop is missing')
    await user.click(closeTarget)
    const confirmation = await screen.findByRole('alertdialog', {
      name: 'Discard unsaved changes?',
    })
    expect(close).not.toHaveBeenCalled()
    fireEvent.click(
      within(confirmation).getByRole('button', { name: 'Discard changes' }),
    )
    expect(close).toHaveBeenCalledOnce()
    expect(save).not.toHaveBeenCalled()
  },
)

it('lists federations, validates a name, creates the federation, and refreshes the list', async () => {
  const federations = [federation]
  const bodies: Array<unknown> = []
  transport.mockImplementation(async (request) => {
    if (request.method === 'POST') {
      const body = (await request.json()) as { name: string }
      bodies.push(body)
      const created = { ...federation, fed_id: 'fed-two', fed_name: body.name }
      federations.push(created)
      return Response.json(created, { status: 201 })
    }
    return Response.json(federations)
  })

  const root = createRootRoute()
  const index = createRoute({
    getParentRoute: () => root,
    path: '/federations',
    component: FederationsList,
  })
  const detail = createRoute({
    getParentRoute: () => root,
    path: '/federations/$fedId',
  })
  vi.spyOn(window, 'scrollTo').mockImplementation(() => {})
  const router = createRouter({
    routeTree: root.addChildren([index, detail]),
    history: createMemoryHistory({ initialEntries: ['/federations'] }),
  })
  mount(<RouterProvider router={router} />)

  expect(await screen.findByText('First federation')).toBeTruthy()
  expect(
    screen.getByRole('link', { name: 'Open federation' }).getAttribute('href'),
  ).toBe('/federations/fed-one')
  fireEvent.click(screen.getByRole('button', { name: 'Create federation' }))
  const editor = await screen.findByRole('dialog', {
    name: 'Create federation',
  })
  fireEvent.click(within(editor).getByRole('button', { name: 'Create' }))
  expect(await screen.findByText('Enter a federation name.')).toBeTruthy()
  expect(bodies).toEqual([])

  fireEvent.change(within(editor).getByLabelText('Federation name'), {
    target: { value: '  Second federation  ' },
  })
  fireEvent.click(within(editor).getByRole('button', { name: 'Create' }))
  expect(await screen.findByText('Second federation')).toBeTruthy()
  expect(bodies).toEqual([{ name: 'Second federation' }])
})

it('paginates by response metadata and sends unban only after confirmation', async () => {
  let total = 51
  transport.mockImplementation((request) => {
    const url = new URL(request.url)
    if (request.method === 'DELETE') {
      expect(url.pathname).toBe('/api/v1/federations/fed-one/bans/51')
      total--
      return Promise.resolve(new Response(null, { status: 204 }))
    }
    const offset = Number(url.searchParams.get('offset'))
    const limit = Number(url.searchParams.get('limit'))
    const items = Array.from(
      { length: Math.max(0, Math.min(total - offset, limit)) },
      (_, index) => buildBan(offset + index + 1),
    )
    return Promise.resolve(
      Response.json({
        items,
        total,
        limit,
        offset,
        has_more: offset + items.length < total,
      }),
    )
  })
  const deletes = () =>
    transport.mock.calls.filter(([request]) => request.method === 'DELETE')

  mount(<FederationBans fedId="fed-one" />)
  expect(await screen.findByText('Showing 1–50 of 51 bans')).toBeTruthy()
  fireEvent.click(
    screen.getByRole<HTMLButtonElement>('button', { name: 'Next' }),
  )
  expect(await screen.findByText('Showing 51–51 of 51 bans')).toBeTruthy()
  expect(
    screen.getByRole<HTMLButtonElement>('button', { name: 'Next' }).disabled,
  ).toBe(true)
  fireEvent.click(screen.getByRole('button', { name: 'Unban' }))
  const dialog = await screen.findByRole('alertdialog', {
    name: 'Unban user 51?',
  })
  expect(deletes()).toHaveLength(0)
  fireEvent.click(within(dialog).getByRole('button', { name: 'Cancel' }))
  await waitFor(() => expect(screen.queryByRole('alertdialog')).toBeNull())
  expect(deletes()).toHaveLength(0)

  fireEvent.click(screen.getByRole('button', { name: 'Unban' }))
  fireEvent.click(
    within(await screen.findByRole('alertdialog')).getByRole('button', {
      name: 'Unban',
    }),
  )
  expect(await screen.findByText('Showing 1–50 of 50 bans')).toBeTruthy()
  expect(deletes()).toHaveLength(1)
})

it('disables owner actions for a federation administrator and keeps ban access', async () => {
  transport.mockImplementation((request) => {
    if (request.url.endsWith('/bans?limit=50&offset=0')) {
      return Promise.resolve(
        Response.json({
          items: [],
          total: 0,
          limit: 50,
          offset: 0,
          has_more: false,
        }),
      )
    }
    if (request.url.endsWith('/chats'))
      return Promise.resolve(Response.json([]))
    return Promise.resolve(
      Response.json({
        ...federation,
        chat_iids: [],
        subscribed_fed_ids: [],
      }),
    )
  })
  mount(
    <FederationDetail
      fedId="fed-one"
      userId="admin"
      operator={false}
      onDeleted={vi.fn()}
    />,
  )
  expect(
    (
      await screen.findByRole<HTMLButtonElement>('button', {
        name: 'Rename',
      })
    ).disabled,
  ).toBe(true)
  expect(
    screen.getByRole<HTMLButtonElement>('button', {
      name: 'Delete federation',
    }).disabled,
  ).toBe(true)
  fireEvent.click(screen.getByRole('tab', { name: 'Bans' }))
  expect(
    (
      await screen.findByRole<HTMLButtonElement>('button', {
        name: 'Add ban',
      })
    ).disabled,
  ).toBe(false)
})
