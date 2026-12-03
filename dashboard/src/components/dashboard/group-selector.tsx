import { IconUsers } from '@tabler/icons-react'
import { useGroup } from '@/lib/group-context'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
} from '@/components/ui/select'

export function GroupSelector() {
  const {
    groups,
    selectedGroupId,
    setSelectedGroupId,
    selectedGroup,
    isLoading,
  } = useGroup()

  return (
    <Select
      value={selectedGroupId}
      onValueChange={(val) => setSelectedGroupId(val)}
      disabled={isLoading || groups.length === 0}
    >
      <SelectTrigger
        size="sm"
        className="rounded-full border-none bg-black/25 dark:bg-black/25 pr-3 pl-2 py-0.5 text-xs text-white shadow-none backdrop-blur-md hover:bg-black/40 [&_svg]:!text-white h-8"
      >
        {selectedGroup ? (
          <div className="flex items-center gap-2 overflow-hidden">
            {selectedGroup.photo_url ? (
              <img
                src={selectedGroup.photo_url}
                alt={selectedGroup.title}
                className="h-4 w-4 shrink-0 rounded-full object-cover"
              />
            ) : (
              <IconUsers size={12} />
            )}
            <span className="max-w-[120px] truncate font-medium">
              {selectedGroup.title}
            </span>
          </div>
        ) : (
          <span className="text-muted-foreground">
            {isLoading ? 'Loading...' : 'Select Group'}
          </span>
        )}
      </SelectTrigger>

      <SelectContent align="center">
        {groups.map((group) => (
          <SelectItem key={group.chat_iid} value={group.chat_iid}>
            <div className="flex items-center gap-2">
              {group.photo_url ? (
                <img
                  src={group.photo_url}
                  alt={group.title}
                  className="h-5 w-5 rounded-full object-cover shrink-0"
                />
              ) : (
                <div className="bg-muted flex h-5 w-5 shrink-0 items-center justify-center rounded-full">
                  <IconUsers size={12} />
                </div>
              )}
              <span>{group.title}</span>
            </div>
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  )
}
