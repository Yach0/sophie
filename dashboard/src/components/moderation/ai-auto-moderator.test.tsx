import { describe, expect, it } from 'vitest'

describe('AiAutoModerator', () => {
  it('should import successfully', async () => {
    const module = await import('./ai-auto-moderator')
    expect(module.AiAutoModerator).toBeDefined()
    expect(typeof module.AiAutoModerator).toBe('function')
  })
})
