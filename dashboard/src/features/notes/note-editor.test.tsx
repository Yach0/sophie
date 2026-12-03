import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import {
  RouterProvider,
  createMemoryHistory,
  createRootRoute,
  createRoute,
  createRouter,
} from '@tanstack/react-router'
import {
  act,
  cleanup,
  render,
  screen,
  waitFor,
  within,
} from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, expect, it, vi } from 'vitest'
import { noteQueryOptions, notesQueryOptions } from './api'
import type { NoteResponse } from '@/lib/telegram-media'
import type * as TelegramEditor from '@/components/telegram-editor'
import { NoteDetail } from './note-detail'
import { NoteEditor } from './note-editor'

const { get, post, patch, remove } = vi.hoisted(() => ({
  get: vi.fn(),
  post: vi.fn(),
  patch: vi.fn(),
  remove: vi.fn(),
}))

vi.mock('@/shared/api/client', () => ({
  api: { GET: get, POST: post, PATCH: patch, DELETE: remove },
}))
vi.mock('@/components/chat-bubble', () => ({ ChatBubble: () => null }))
vi.mock('@/components/telegram-editor', async (importOriginal) => {
  const original = await importOriginal<typeof TelegramEditor>()
  return { ...original, TelegramMarkdownEditor: () => null }
})

const note: NoteResponse = {
  id: 'welcome-id',
  names: ['welcome'],
  text: 'Hello',
  description: 'Original description',
  ai_description: false,
  note_group: null,
  created_date: null,
  edited_date: null,
  file: null,
  parse_mode: 'html',
}

function showNotes({ canChangeInfo = true, entry = 'welcome-id' } = {}) {
  vi.spyOn(window, 'scrollTo').mockImplementation(() => undefined)
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false, staleTime: Infinity } },
  })
  const root = createRootRoute()
  const index = createRoute({
    getParentRoute: () => root,
    path: '/chats/$chatIid/notes',
    component: () => <h2>Notes list</h2>,
  })
  const create = createRoute({
    getParentRoute: () => root,
    path: '/chats/$chatIid/notes/create',
    component: () => (
      <NoteEditor chatIid="chat" canChangeInfo={canChangeInfo} />
    ),
  })
  const detail = createRoute({
    getParentRoute: () => root,
    path: '/chats/$chatIid/notes/$noteId',
    component: () => (
      <NoteDetail
        chatIid="chat"
        noteId="welcome-id"
        canChangeInfo={canChangeInfo}
      />
    ),
  })
  const router = createRouter({
    routeTree: root.addChildren([index, create, detail]),
    history: createMemoryHistory({
      initialEntries: ['/chats/chat/notes/' + entry],
    }),
  })
  client.setQueryData(notesQueryOptions('chat').queryKey, { notes: [note] })
  render(
    <QueryClientProvider client={client}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  )
  return { client, user: userEvent.setup() }
}

afterEach(() => {
  cleanup()
  vi.resetAllMocks()
  vi.restoreAllMocks()
})

it('shows invalid names inline and does not submit', async () => {
  const { user } = showNotes({ entry: 'create' })
  await user.type(
    await screen.findByRole('textbox', { name: 'Names' }),
    'valid, bad!',
  )
  await user.click(screen.getByRole('button', { name: 'Create note' }))
  expect(screen.getByRole('alert').textContent).toContain('Use only letters')
  expect(post).not.toHaveBeenCalled()
})

it('keeps unsaved changes after a refetch and asks before leaving', async () => {
  get.mockResolvedValue({ data: note, response: new Response() })
  const { client, user } = showNotes()
  const description = await screen.findByRole<HTMLTextAreaElement>('textbox', {
    name: 'Description',
  })
  await user.clear(description)
  await user.type(description, 'My draft')

  get.mockResolvedValue({
    data: { ...note, description: 'Updated on server' },
    response: new Response(),
  })
  await act(() =>
    client.invalidateQueries({
      queryKey: noteQueryOptions('chat', 'welcome-id').queryKey,
    }),
  )
  expect(description.value).toBe('My draft')

  await user.click(screen.getByRole('link', { name: 'Back to notes' }))
  const warning = await screen.findByRole('alertdialog', {
    name: 'Discard unsaved changes?',
  })
  await user.click(within(warning).getByRole('button', { name: 'Cancel' }))
  expect(description.value).toBe('My draft')

  await user.click(screen.getByRole('link', { name: 'Back to notes' }))
  const confirm = await screen.findByRole('alertdialog', {
    name: 'Discard unsaved changes?',
  })
  await user.click(
    within(confirm).getByRole('button', { name: 'Discard changes' }),
  )
  expect(
    await screen.findByRole('heading', { name: 'Notes list' }),
  ).toBeTruthy()
})

it('refreshes the saved description while the form is clean', async () => {
  get.mockResolvedValue({ data: note, response: new Response() })
  const { client } = showNotes()
  const description = await screen.findByRole<HTMLTextAreaElement>('textbox', {
    name: 'Description',
  })
  get.mockResolvedValue({
    data: { ...note, description: 'Updated on server' },
    response: new Response(),
  })
  await act(() =>
    client.invalidateQueries({
      queryKey: noteQueryOptions('chat', 'welcome-id').queryKey,
    }),
  )
  await waitFor(() => expect(description.value).toBe('Updated on server'))
  expect(
    screen.getByRole('button', { name: 'Save changes' }).matches(':disabled'),
  ).toBe(true)
})

it('disables edits and deletion without change-info permission', async () => {
  get.mockResolvedValue({ data: note, response: new Response() })
  const { user } = showNotes({ canChangeInfo: false })
  expect(
    (await screen.findByRole('textbox', { name: 'Names' })).matches(
      ':disabled',
    ),
  ).toBe(true)
  expect(
    screen.getByRole('switch', { name: 'Link preview' }).matches(':disabled'),
  ).toBe(true)
  const save = screen.getByRole('button', { name: 'Save changes' })
  const deleteButton = screen.getByRole('button', { name: 'Delete note' })
  expect(save.matches(':disabled')).toBe(true)
  expect(deleteButton.matches(':disabled')).toBe(true)
  await user.click(deleteButton)
  expect(screen.queryByRole('alertdialog')).toBeNull()
  expect(remove).not.toHaveBeenCalled()
})

it('deletes only after confirmation and removes the note from both caches', async () => {
  get.mockImplementation((path: string) =>
    Promise.resolve({
      data: path.endsWith('/{note_id}') ? note : { notes: [] },
      response: new Response(),
    }),
  )
  remove.mockResolvedValue({ response: new Response(null, { status: 204 }) })
  const { client, user } = showNotes()
  await user.click(await screen.findByRole('button', { name: 'Delete note' }))
  const dialog = await screen.findByRole('alertdialog', {
    name: 'Delete this note?',
  })
  expect(remove).not.toHaveBeenCalled()
  await user.click(within(dialog).getByRole('button', { name: 'Delete note' }))

  expect(
    await screen.findByRole('heading', { name: 'Notes list' }),
  ).toBeTruthy()
  expect(remove).toHaveBeenCalledWith('/v1/chats/{chat_iid}/notes/{note_id}', {
    params: { path: { chat_iid: 'chat', note_id: 'welcome-id' } },
  })
  expect(
    client.getQueryData(noteQueryOptions('chat', 'welcome-id').queryKey),
  ).toBeUndefined()
  expect(
    client.getQueryData(notesQueryOptions('chat').queryKey)?.notes,
  ).toEqual([])
})

it('shows a missing note with a back link instead of an editor', async () => {
  get.mockResolvedValue({ response: new Response(null, { status: 404 }) })
  showNotes()
  expect(
    await screen.findByRole('heading', { name: 'Note not found' }),
  ).toBeTruthy()
  expect(
    screen.getByRole('link', { name: 'Back to notes' }).getAttribute('href'),
  ).toBe('/chats/chat/notes')
  expect(screen.queryByRole('textbox', { name: 'Names' })).toBeNull()
  await waitFor(() => expect(get).toHaveBeenCalledTimes(1))
})

it('sends a partial edit and clears the navigation guard after saving', async () => {
  const saved = { ...note, description: 'Updated description' }
  get.mockImplementation((path: string) =>
    Promise.resolve({
      data: path.endsWith('/{note_id}') ? note : { notes: [saved] },
      response: new Response(),
    }),
  )
  patch.mockImplementation(() => {
    get.mockImplementation((path: string) =>
      Promise.resolve({
        data: path.endsWith('/{note_id}') ? saved : { notes: [saved] },
        response: new Response(),
      }),
    )
    return Promise.resolve({ data: saved, response: new Response() })
  })
  const { user } = showNotes()
  const description = await screen.findByRole('textbox', {
    name: 'Description',
  })
  await user.clear(description)
  await user.type(description, 'Updated description')
  await user.click(screen.getByRole('button', { name: 'Save changes' }))

  await waitFor(() =>
    expect(patch).toHaveBeenCalledWith('/v1/chats/{chat_iid}/notes/{note_id}', {
      params: { path: { chat_iid: 'chat', note_id: 'welcome-id' } },
      body: { description: 'Updated description' },
    }),
  )
  await waitFor(() =>
    expect(
      screen.getByRole('button', { name: 'Save changes' }).matches(':disabled'),
    ).toBe(true),
  )
  await user.click(screen.getByRole('link', { name: 'Back to notes' }))
  expect(
    await screen.findByRole('heading', { name: 'Notes list' }),
  ).toBeTruthy()
})
