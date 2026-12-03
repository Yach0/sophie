import { describe, expect, it } from 'vitest'

describe('DisablingManager', () => {
  it('should import successfully', async () => {
    const module = await import('./disabling-manager')
    expect(module.DisablingManager).toBeDefined()
    expect(typeof module.DisablingManager).toBe('function')
  })
})
