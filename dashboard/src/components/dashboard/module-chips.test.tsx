import { describe, expect, it } from 'vitest'
import {
  getActiveModule,
  getModuleNavigationTarget,
  isModulePath,
} from './module-chips-utils'
import { modules } from '@/lib/modules'

describe('ModuleChips helpers', () => {
  it('keeps all expected module labels configured', () => {
    expect(modules.map((module) => module.label)).toEqual([
      'Notes',
      'Moderation',
      'Commands',
      'AI',
      'Federations',
      'Logging',
    ])
  })

  it('matches active modules for nested routes', () => {
    expect(getActiveModule('/notes/create')?.to).toBe('/notes')
    expect(getActiveModule('/moderation/rules')?.to).toBe('/moderation')
    expect(getActiveModule('/disabling')?.to).toBe('/disabling')
  })

  it('accepts only configured module paths as navigation targets', () => {
    expect(isModulePath('/logging')).toBe(true)
    expect(getModuleNavigationTarget(['/logging'])).toBe('/logging')
    expect(getModuleNavigationTarget(['/unknown'])).toBeNull()
    expect(getModuleNavigationTarget([])).toBeNull()
  })
})
