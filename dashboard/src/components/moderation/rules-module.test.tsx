import { describe, expect, it } from 'vitest'

describe('RulesModule', () => {
  it('should import successfully', async () => {
    const module = await import('./rules-module')
    expect(module.RulesModule).toBeDefined()
    expect(typeof module.RulesModule).toBe('function')
  })
})
