import { describe, expect, it } from 'vitest'
import { resolveSelectedGroupId } from './groups'
import type { Group } from './groups'

describe('resolveSelectedGroupId', () => {
  const groups = [{ chat_iid: 'group-1' }, { chat_iid: 'group-2' }] as Array<
    Pick<Group, 'chat_iid'>
  >

  it('returns null while groups are still loading to prevent unvalidated access', () => {
    expect(
      resolveSelectedGroupId('group-1', groups as Array<Group>, true),
    ).toBeNull()
  })

  it('keeps valid persisted selections', () => {
    expect(
      resolveSelectedGroupId('group-1', groups as Array<Group>, false),
    ).toBe('group-1')
  })

  it('clears stale persisted selections', () => {
    expect(
      resolveSelectedGroupId('missing', groups as Array<Group>, false),
    ).toBeNull()
  })
})
