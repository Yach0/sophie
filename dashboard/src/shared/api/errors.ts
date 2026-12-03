import { t } from 'ttag'

function readErrorMessage(error: unknown): string | undefined {
  if (typeof error !== 'object' || error === null) return undefined
  if ('message' in error && typeof error.message === 'string')
    return error.message
  if ('detail' in error && typeof error.detail === 'string') return error.detail
  return undefined
}

export class ApiError extends Error {
  readonly code: string | undefined
  readonly detail: unknown

  constructor(
    readonly status: number,
    payload: unknown,
  ) {
    super(readErrorMessage(payload) ?? t`The request failed.`)
    this.name = 'ApiError'
    const error = typeof payload === 'object' && payload !== null ? payload : {}
    this.code =
      'code' in error && typeof error.code === 'string' ? error.code : undefined
    this.detail = 'detail' in error ? error.detail : undefined
  }
}

export function getApiErrorMessage(
  error: unknown,
  fallback = t`The request failed.`,
): string {
  return readErrorMessage(error) ?? fallback
}

export function isApiErrorStatus(
  error: unknown,
  status: number,
): error is ApiError {
  return error instanceof ApiError && error.status === status
}
