import { toast } from 'sonner'

const MAX_ERROR_MESSAGE_LENGTH = 200

/**
 * Sanitize an error message to prevent leaking internal details.
 * Strips potential stack traces, file paths, and SQL/code fragments.
 */
function sanitizeErrorMessage(message: string): string {
  // Truncate overly long messages
  let sanitized = message.slice(0, MAX_ERROR_MESSAGE_LENGTH)

  // Strip anything that looks like a file path
  sanitized = sanitized.replace(/\/[\w./]+\.\w+/g, '[path]')

  // Strip anything that looks like a stack trace line
  sanitized = sanitized.replace(/at\s+\w+.*\(.*\)/g, '')

  // Strip potential SQL fragments
  sanitized = sanitized.replace(
    /\b(SELECT|INSERT|UPDATE|DELETE|FROM|WHERE|JOIN)\b/gi,
    '[query]',
  )

  return sanitized.trim() || 'An unexpected error occurred'
}

/**
 * Extracts a human-readable error message from an API error response.
 * Sanitizes output to prevent leaking internal implementation details.
 */
export function getErrorMessage(
  error: any,
  defaultMsg = 'An unexpected error occurred',
): string {
  if (!error) return defaultMsg

  // Check for FastAPI detail list
  if (Array.isArray(error.detail) && error.detail.length > 0) {
    const firstError = error.detail[0]
    const msg = firstError.msg
    if (typeof msg === 'string') {
      return sanitizeErrorMessage(msg)
    }
    return defaultMsg
  }

  // Check for direct detail string
  if (typeof error.detail === 'string') {
    return sanitizeErrorMessage(error.detail)
  }

  // Check for message property
  if (typeof error.message === 'string') {
    return sanitizeErrorMessage(error.message)
  }

  return defaultMsg
}

/**
 * Common onError handler for mutations that shows a toast message.
 */
export function handleMutationError(error: any, title = 'Operation failed') {
  const message = getErrorMessage(error)
  toast.error(`${title}: ${message}`)
}

export function updateWithPatch<TState extends object>(
  state: TState,
  patch: Partial<TState>,
): TState {
  return { ...state, ...patch }
}
