import { toast } from 'sonner'

export function onMutationSuccess(message: string, after?: () => void) {
  return () => {
    toast.success(message)
    after?.()
  }
}
