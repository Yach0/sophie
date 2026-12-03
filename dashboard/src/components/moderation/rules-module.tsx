import { useQuery } from '@tanstack/react-query'
import { useGroup } from '@/lib/group-context'
import { rulesQueryOptions } from '@/lib/rules'
import { Loading } from '@/components/ui/loading'
import { RulesEditor } from '@/components/rules/rules-editor'

export function RulesModule() {
  const { selectedGroupId, isLoading: isGroupLoading } = useGroup()

  const { data: rules, isLoading: isRulesLoading } = useQuery({
    ...rulesQueryOptions(selectedGroupId ?? ''),
    enabled: !!selectedGroupId,
  })

  if (isGroupLoading || isRulesLoading) {
    return (
      <div className="flex h-64 items-center justify-center">
        <Loading />
      </div>
    )
  }

  if (!selectedGroupId) {
    return (
      <div className="flex flex-col items-center justify-center h-64 text-center">
        <h2 className="text-xl font-semibold">No group selected</h2>
        <p className="text-muted-foreground">Please select a group first</p>
      </div>
    )
  }

  return (
    <div className="flex flex-col gap-6 mx-auto w-full">
      <div className="flex flex-col gap-2">
        <h1 className="text-3xl font-bold">Rules Management</h1>
        <p className="text-muted-foreground">
          Configure the rules message for your group
        </p>
      </div>
      <RulesEditor
        key={JSON.stringify({
          chatIid: selectedGroupId,
          text: rules?.text || '',
          buttons: rules?.buttons || [],
          preview: rules?.preview || false,
        })}
        rules={rules}
        chatIid={selectedGroupId}
      />
    </div>
  )
}
