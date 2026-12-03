import { describe, expect, it } from 'vitest'

describe('RulesEditor', () => {
  it('should import successfully', async () => {
    const module = await import('./rules-editor')
    expect(module.RulesEditor).toBeDefined()
    expect(typeof module.RulesEditor).toBe('function')
  })
})
