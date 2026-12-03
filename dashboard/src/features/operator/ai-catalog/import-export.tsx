import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useRef, useState } from 'react'
import { ngettext, msgid, t } from 'ttag'
import { Button } from '@/components/ui/button'
import { $api } from '@/shared/api/client'
import { getApiErrorMessage } from '@/shared/api/errors'
import { useLocale } from '@/shared/i18n'
import { EditorDialog } from '@/shared/ui/editor-dialog'
import { ConfirmDialog } from '@/shared/ui/confirm-dialog'
import { RequestError } from '../ui'
import { useInvalidateCatalog } from './catalog-data'
import { catalogImportSchema } from './catalog-forms'
import type { components } from '@/lib/api-schema'

type Import = components['schemas']['CatalogExport'] & {
  models: NonNullable<components['schemas']['CatalogExport']['models']>
}

export function ImportExport() {
  useLocale()
  const fileInput = useRef<HTMLInputElement>(null)
  const [draft, setDraft] = useState<Import>()
  const [confirmReplace, setConfirmReplace] = useState(false)
  const [showResult, setShowResult] = useState(false)
  const queryClient = useQueryClient()
  const invalidate = useInvalidateCatalog()
  const loadFile = useMutation({
    mutationFn: async (file: File) => {
      const source = await file.text()
      let json: unknown
      try {
        json = JSON.parse(source)
      } catch {
        throw new Error(t`The file is not valid JSON.`)
      }
      const result = catalogImportSchema().safeParse(json)
      if (!result.success)
        throw new Error(t`Choose a catalog export with a valid models list.`)
      return result.data
    },
    onSuccess: setDraft,
  })
  const send = $api.useMutation('post', '/v1/operator/ai/catalog/import', {
    onSettled: invalidate,
    onSuccess: () => {
      setConfirmReplace(false)
      setDraft(undefined)
      setShowResult(true)
    },
  })
  const download = useMutation({
    mutationFn: async () => {
      const data = await queryClient.fetchQuery(
        $api.queryOptions('get', '/v1/operator/ai/catalog/export'),
      )
      const url = URL.createObjectURL(
        new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' }),
      )
      const link = document.createElement('a')
      link.href = url
      link.download =
        'sophie-ai-catalog-' + new Date().toISOString().slice(0, 10) + '.json'
      link.click()
      setTimeout(() => URL.revokeObjectURL(url), 0)
    },
  })

  function runImport(replace: boolean) {
    if (draft) send.mutate({ params: { query: { replace } }, body: draft })
  }

  const count = draft?.models.length ?? 0
  const {
    models_created: created = 0,
    models_updated: updated = 0,
    deleted = 0,
  } = send.data ?? {}
  return (
    <>
      <input
        ref={fileInput}
        type="file"
        accept=".json,application/json"
        hidden
        aria-label={t`Catalog JSON file`}
        onChange={(event) => {
          const file = event.currentTarget.files?.[0]
          event.currentTarget.value = ''
          if (!file) return
          send.reset()
          loadFile.mutate(file)
        }}
      />
      <Button
        variant="outline"
        disabled={download.isPending}
        onClick={() => download.mutate()}
      >{t`Export JSON`}</Button>
      <Button
        variant="outline"
        disabled={loadFile.isPending}
        onClick={() => fileInput.current?.click()}
      >{t`Import JSON`}</Button>
      <RequestError error={loadFile.error ?? download.error} />
      {draft && (
        <EditorDialog
          title={t`Import catalog`}
          onClose={() => setDraft(undefined)}
          dirty
          pending={send.isPending}
        >
          <p>
            {ngettext(
              msgid`This file contains ${count} model.`,
              `This file contains ${count} models.`,
              count,
            )}
          </p>
          <p className="text-sm text-muted-foreground">{t`Merge adds or updates models by name. Replace also removes models absent from the file. The import applies to models only.`}</p>
          <RequestError error={send.error} />
          <div className="flex flex-wrap justify-end gap-2">
            <Button
              variant="outline"
              disabled={send.isPending}
              onClick={() => runImport(false)}
            >{t`Merge models`}</Button>
            <Button
              variant="destructive"
              disabled={send.isPending}
              onClick={() => setConfirmReplace(true)}
            >{t`Replace models`}</Button>
          </div>
          <ConfirmDialog
            open={confirmReplace}
            onOpenChange={setConfirmReplace}
            title={t`Replace the catalog models?`}
            description={
              send.error
                ? getApiErrorMessage(send.error)
                : t`This deletes every model absent from the import file.`
            }
            destructive
            confirmLabel={t`Replace models`}
            pending={send.isPending}
            onConfirm={() => runImport(true)}
          />
        </EditorDialog>
      )}
      {showResult && send.data && (
        <EditorDialog
          title={t`Import complete`}
          onClose={() => setShowResult(false)}
        >
          <ul className="grid gap-1 text-sm">
            <li>{t`Models created: ${created}`}</li>
            <li>{t`Models updated: ${updated}`}</li>
            <li>{t`Models deleted: ${deleted}`}</li>
          </ul>
        </EditorDialog>
      )}
    </>
  )
}
