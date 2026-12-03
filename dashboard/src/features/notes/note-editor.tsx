import { useForm, useSelector } from '@tanstack/react-form'
import { useBlocker, useRouter } from '@tanstack/react-router'
import { useId, useLayoutEffect, useState } from 'react'
import { t } from 'ttag'
import { Switch } from '@/components/animate-ui/components/base/switch'
import { ChatBubble } from '@/components/chat-bubble'
import {
  TelegramEditorMediaProvider,
  TelegramMarkdownEditor,
  htmlToTelegram,
} from '@/components/telegram-editor'
import { ButtonsEditor } from '@/components/telegram-editor/buttons-editor'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Textarea } from '@/components/ui/textarea'
import type {
  NoteResponse,
  ResolvedTelegramMediaMap,
} from '@/lib/telegram-media'
import { useLocale } from '@/shared/i18n'
import { ConfirmDialog } from '@/shared/ui/confirm-dialog'
import {
  useCreateNoteMutation,
  useDeleteNoteMutation,
  useUpdateNoteMutation,
} from './api'
import { NotesBackLink } from './back-link'
import {
  createNoteBody,
  createNoteDraft,
  updateNoteBody,
  validateNoteNames,
} from './note-form'

interface NoteEditorProps {
  chatIid: string
  canChangeInfo: boolean
  resolvedMedia?: ResolvedTelegramMediaMap
  existing?: { id: string; note: NoteResponse }
}

export function NoteEditor({
  chatIid,
  canChangeInfo,
  resolvedMedia,
  existing,
}: NoteEditorProps) {
  useLocale()
  const router = useRouter()
  const id = useId()
  const [confirmDelete, setConfirmDelete] = useState(false)
  const note = existing?.note
  const [snapshot, setSnapshot] = useState(() => ({
    note,
    draft: createNoteDraft(note),
  }))
  const initial = snapshot.draft
  const create = useCreateNoteMutation(chatIid)
  const update = useUpdateNoteMutation(chatIid)
  const remove = useDeleteNoteMutation(chatIid)
  const pending = create.isPending || update.isPending || remove.isPending
  const locked = !canChangeInfo || pending
  const richContent = Boolean(note?.rich_message)
  const files = note?.files?.length ? note.files : note?.file ? [note.file] : []
  const sticker = files.some((file) => file.type === 'sticker')

  function validateNames({ value }: { value: string }): string | undefined {
    if (existing && value === initial.names) return undefined
    return validateNoteNames(value)
  }

  const form = useForm({
    defaultValues: initial,
    onSubmit: async ({ value }) => {
      if (locked) return
      const pathname = router.state.location.pathname
      if (existing) {
        const patch = updateNoteBody(value, initial)
        if (!Object.keys(patch).length) return
        const saved = await update
          .mutateAsync({ noteId: existing.id, body: patch })
          .catch(() => undefined)
        if (saved) {
          const draft = createNoteDraft(saved)
          setSnapshot({ note, draft })
          form.reset(draft)
        }
      } else {
        const saved = await create
          .mutateAsync(createNoteBody(value))
          .catch(() => undefined)
        if (!saved || router.state.location.pathname !== pathname) return
        if (saved.id) {
          await router.navigate({
            to: '/chats/$chatIid/notes/$noteId',
            params: { chatIid, noteId: saved.id },
            ignoreBlocker: true,
            replace: true,
          })
        } else {
          await router.navigate({
            to: '/chats/$chatIid/notes',
            params: { chatIid },
            ignoreBlocker: true,
          })
        }
      }
    },
  })
  const pristine = useSelector(form.store, (state) => state.isDefaultValue)
  if (pristine && !pending && snapshot.note !== note) {
    setSnapshot({ note, draft: createNoteDraft(note) })
  }
  useLayoutEffect(() => {
    if (form.state.values !== initial) form.reset(initial)
  }, [form, initial])

  const blocker = useBlocker({
    shouldBlockFn: ({ current, next }) =>
      current.pathname !== next.pathname && !form.state.isDefaultValue,
    enableBeforeUnload: () => !form.state.isDefaultValue,
    withResolver: true,
  })

  async function deleteNote(): Promise<void> {
    if (!existing || locked) return
    const pathname = router.state.location.pathname
    const deleted = await remove.mutateAsync(existing.id).then(
      () => true,
      () => false,
    )
    if (deleted && router.state.location.pathname === pathname) {
      await router.navigate({
        to: '/chats/$chatIid/notes',
        params: { chatIid },
        ignoreBlocker: true,
        replace: true,
      })
    }
  }

  return (
    <section className="grid gap-4 rounded-lg border p-4">
      <NotesBackLink chatIid={chatIid} />
      <h2 className="text-xl font-semibold">
        {existing ? t`Note details` : t`New note`}
      </h2>
      <TelegramEditorMediaProvider resolvedMedia={resolvedMedia}>
        <form
          className="grid gap-4"
          onSubmit={(event) => {
            event.preventDefault()
            if (!locked) void form.handleSubmit()
          }}
        >
          <fieldset className="grid min-w-0 gap-4" disabled={locked}>
            <form.Field
              name="names"
              validators={{ onChange: validateNames, onSubmit: validateNames }}
            >
              {(field) => {
                const error = field.state.meta.errors[0]
                return (
                  <div className="grid gap-2">
                    <Label htmlFor={id + '-names'}>{t`Names`}</Label>
                    <Input
                      id={id + '-names'}
                      value={field.state.value}
                      onChange={(event) =>
                        field.handleChange(event.currentTarget.value)
                      }
                      onBlur={field.handleBlur}
                      aria-invalid={Boolean(error)}
                      aria-describedby={
                        id +
                        '-names-hint' +
                        (error ? ' ' + id + '-names-error' : '')
                      }
                    />
                    <p
                      id={id + '-names-hint'}
                      className="text-sm text-muted-foreground"
                    >{t`Separate names with commas or spaces.`}</p>
                    {error && (
                      <p
                        id={id + '-names-error'}
                        role="alert"
                        className="text-sm text-destructive"
                      >
                        {error}
                      </p>
                    )}
                  </div>
                )
              }}
            </form.Field>

            <form.Field name="html">
              {(content) => (
                <form.Field name="buttons">
                  {(buttons) => (
                    <div className="grid min-w-0 gap-4">
                      <div className="grid min-w-0 gap-2">
                        <h3 className="text-sm font-medium">{t`Message content`}</h3>
                        {richContent ? (
                          <p className="text-sm text-muted-foreground">{t`Edit this Rich message in Telegram.`}</p>
                        ) : sticker ? (
                          <>
                            <p className="text-sm text-muted-foreground">{t`Sticker notes have no text.`}</p>
                            {!locked && (
                              <ButtonsEditor
                                buttons={buttons.state.value}
                                onChange={buttons.handleChange}
                              />
                            )}
                          </>
                        ) : (
                          <TelegramMarkdownEditor
                            value={content.state.value}
                            onChange={locked ? undefined : content.handleChange}
                            buttons={buttons.state.value}
                            onButtonsChange={
                              locked ? undefined : buttons.handleChange
                            }
                            readOnly={locked}
                            debounce={0}
                            placeholder={t`Write the note message…`}
                          />
                        )}
                      </div>
                      <div className="grid gap-2">
                        <h3 className="text-sm font-medium">{t`Preview`}</h3>
                        <div className="min-w-0 overflow-hidden rounded-lg border bg-muted/40 p-3">
                          <ChatBubble
                            content={htmlToTelegram(content.state.value)}
                            buttons={buttons.state.value}
                            mediaId={files[0]?.id}
                            contentType={files[0]?.type}
                            stackMode={files.length > 1 ? 'first' : 'single'}
                          />
                          {files.slice(1).map((file, index) => (
                            <ChatBubble
                              key={file.id + '-' + index}
                              mediaId={file.id}
                              contentType={file.type}
                              stackMode={
                                index === files.length - 2 ? 'last' : 'middle'
                              }
                            />
                          ))}
                        </div>
                      </div>
                    </div>
                  )}
                </form.Field>
              )}
            </form.Field>

            <form.Field name="description">
              {(field) => (
                <div className="grid gap-2">
                  <Label htmlFor={id + '-description'}>{t`Description`}</Label>
                  <Textarea
                    id={id + '-description'}
                    value={field.state.value}
                    onChange={(event) =>
                      field.handleChange(event.currentTarget.value)
                    }
                  />
                </div>
              )}
            </form.Field>
            <form.Field name="noteGroup">
              {(field) => (
                <div className="grid gap-2">
                  <Label htmlFor={id + '-group'}>{t`Note group`}</Label>
                  <Input
                    id={id + '-group'}
                    value={field.state.value}
                    onChange={(event) =>
                      field.handleChange(event.currentTarget.value)
                    }
                  />
                </div>
              )}
            </form.Field>
            <form.Field name="aiDescription">
              {(field) => (
                <label className="flex w-fit items-center gap-2 text-sm">
                  <Switch
                    nativeButton
                    checked={field.state.value}
                    disabled={locked}
                    onCheckedChange={field.handleChange}
                  />
                  {t`AI description`}
                </label>
              )}
            </form.Field>
            <form.Field name="preview">
              {(field) => (
                <label className="flex w-fit items-center gap-2 text-sm">
                  <Switch
                    nativeButton
                    checked={field.state.value}
                    disabled={locked}
                    onCheckedChange={field.handleChange}
                  />
                  {t`Link preview`}
                </label>
              )}
            </form.Field>
          </fieldset>
          <div className="flex flex-wrap gap-2">
            <Button
              type="submit"
              disabled={locked || (Boolean(existing) && pristine)}
            >
              {create.isPending || update.isPending
                ? t`Saving…`
                : existing
                  ? t`Save changes`
                  : t`Create note`}
            </Button>
            {existing && (
              <Button
                type="button"
                variant="destructive"
                disabled={locked}
                onClick={() => setConfirmDelete(true)}
              >
                {t`Delete note`}
              </Button>
            )}
          </div>
        </form>
      </TelegramEditorMediaProvider>
      <ConfirmDialog
        open={blocker.status === 'blocked'}
        onOpenChange={(open) => {
          if (!open && blocker.status === 'blocked') blocker.reset()
        }}
        title={t`Discard unsaved changes?`}
        description={t`Your changes will be lost if you leave this note.`}
        confirmLabel={t`Discard changes`}
        destructive
        onConfirm={() => {
          if (blocker.status === 'blocked') blocker.proceed()
        }}
      />
      <ConfirmDialog
        open={confirmDelete && canChangeInfo}
        onOpenChange={setConfirmDelete}
        title={t`Delete this note?`}
        description={t`This removes the note and all its names from this chat.`}
        confirmLabel={t`Delete note`}
        destructive
        pending={remove.isPending}
        onConfirm={() => void deleteNote()}
      />
    </section>
  )
}
