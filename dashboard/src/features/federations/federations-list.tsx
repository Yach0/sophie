import { useQuery, useQueryClient } from '@tanstack/react-query'
import { Link } from '@tanstack/react-router'
import { useState } from 'react'
import { t } from 'ttag'
import { Button, buttonVariants } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { $api } from '@/shared/api/client'
import { useLocale } from '@/shared/i18n'
import { federationsQuery, federationNameSchema } from './federation-data'
import { FederationError, FederationTextEditor } from './federation-ui'

export function FederationsList() {
  useLocale()
  const queryClient = useQueryClient()
  const federations = useQuery(federationsQuery)
  const [creating, setCreating] = useState(false)
  const create = $api.useMutation('post', '/v1/federations', {
    onSuccess: () =>
      queryClient.invalidateQueries({ queryKey: federationsQuery.queryKey }),
  })

  return (
    <section className="grid gap-3">
      <div className="flex items-center justify-between gap-2">
        <h2 className="text-lg font-semibold">{t`Your federations`}</h2>
        <Button
          onClick={() => setCreating(true)}
        >{t`Create federation`}</Button>
      </div>
      {federations.isPending && <p role="status">{t`Loading federations…`}</p>}
      <FederationError error={federations.error} />
      {federations.data?.length === 0 && (
        <p className="text-sm text-muted-foreground">{t`You do not manage any federations yet.`}</p>
      )}
      {federations.data?.map((federation) => (
        <Card
          key={federation.fed_id}
          className="flex-row flex-wrap items-center justify-between gap-3 p-3"
        >
          <div className="min-w-0">
            <h3 className="break-all font-medium">{federation.fed_name}</h3>
            <code className="break-all text-xs text-muted-foreground">
              {federation.fed_id}
            </code>
          </div>
          <Link
            className={buttonVariants({ variant: 'outline', size: 'sm' })}
            to="/federations/$fedId"
            params={{ fedId: federation.fed_id }}
          >{t`Open federation`}</Link>
        </Card>
      ))}
      {creating && (
        <FederationTextEditor
          title={t`Create federation`}
          label={t`Federation name`}
          submitLabel={t`Create`}
          schema={federationNameSchema()}
          onClose={() => setCreating(false)}
          onSave={(name) => create.mutateAsync({ body: { name } })}
        />
      )}
    </section>
  )
}
