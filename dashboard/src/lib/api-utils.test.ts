import { beforeEach, describe, expect, it, vi } from 'vitest'
import { toast } from 'sonner'
import { getErrorMessage, handleMutationError } from './api-utils'

vi.mock('sonner', () => ({
  toast: {
    error: vi.fn(),
  },
}))

describe('getErrorMessage', () => {
  it('should return default message when error is null/undefined', () => {
    expect(getErrorMessage(null)).toBe('An unexpected error occurred')
    expect(getErrorMessage(undefined)).toBe('An unexpected error occurred')
    expect(getErrorMessage(null, 'Custom default')).toBe('Custom default')
  })

  it('should extract message from FastAPI detail array', () => {
    const error = {
      detail: [
        { msg: 'First error', type: 'value_error' },
        { msg: 'Second error', type: 'value_error' },
      ],
    }
    expect(getErrorMessage(error)).toBe('First error')
  })

  it('should handle empty FastAPI detail array', () => {
    const error = { detail: [] }
    expect(getErrorMessage(error)).toBe('An unexpected error occurred')
  })

  it('should extract message from direct detail string', () => {
    const error = { detail: 'Direct error message' }
    expect(getErrorMessage(error)).toBe('Direct error message')
  })

  it('should extract message from message property', () => {
    const error = { message: 'Error message' }
    expect(getErrorMessage(error)).toBe('Error message')
  })

  it('should prefer detail over message', () => {
    const error = { detail: 'Detail message', message: 'Message property' }
    expect(getErrorMessage(error)).toBe('Detail message')
  })

  it('should return default message when no known error format', () => {
    const error = { unknown: 'Unknown format' }
    expect(getErrorMessage(error)).toBe('An unexpected error occurred')
  })

  it('should return default message for empty object', () => {
    const error = {}
    expect(getErrorMessage(error)).toBe('An unexpected error occurred')
  })
})

describe('handleMutationError', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('should show toast with extracted error message', () => {
    const error = { detail: 'Test error' }
    handleMutationError(error, 'Test operation')

    expect(toast.error).toHaveBeenCalledWith('Test operation: Test error')
  })

  it('should use default title when not provided', () => {
    const error = { detail: 'Test error' }
    handleMutationError(error)

    expect(toast.error).toHaveBeenCalledWith('Operation failed: Test error')
  })

  it('should handle complex error objects', () => {
    const error = {
      detail: [{ msg: 'Validation failed', type: 'validation_error' }],
    }
    handleMutationError(error, 'Save failed')

    expect(toast.error).toHaveBeenCalledWith('Save failed: Validation failed')
  })

  it('should use default error message for unknown error format', () => {
    const error = { unknown: 'format' }
    handleMutationError(error)

    expect(toast.error).toHaveBeenCalledWith(
      'Operation failed: An unexpected error occurred',
    )
  })
})
