import { describe, expect, it, vi } from 'vitest'
import { render } from '@testing-library/react'
import { LoggingPage } from './logging'
import type { Mock } from 'vitest'
import type { ReactNode } from 'react'
import { useGroup } from '@/lib/group-context'
import { $api } from '@/lib/api'
import { ensureDom } from '@/components/telegram-editor/__tests__/test-dom'

ensureDom()

// Mock dependencies
vi.mock('@/lib/group-context', () => ({
  useGroup: vi.fn(),
}))

vi.mock('@/lib/api', () => ({
  $api: {
    useQuery: vi.fn(),
  },
}))

vi.mock('@tanstack/react-router', () => ({
  createFileRoute: () => () => ({}),
  useNavigate: vi.fn(() => vi.fn()),
  useRouterState: vi.fn((opts) => {
    const state = { location: { pathname: '/logging' } }
    return opts?.select ? opts.select(state) : state
  }),
}))

vi.mock('@/components/dashboard/dashboard-shell', () => ({
  DashboardShell: ({
    children,
    header,
  }: {
    children: ReactNode
    header?: ReactNode
  }) => (
    <div>
      <div data-testid="header">{header}</div>
      {children}
    </div>
  ),
}))

vi.mock('@/components/dashboard/module-chips', () => ({
  ModuleChips: () => <div data-testid="module-chips" />,
}))

vi.mock('@/components/ui/loading', () => ({
  Loading: () => <div data-testid="loading" />,
}))

const mockUseGroup = useGroup as unknown as Mock
const mockUseQuery = $api.useQuery as unknown as Mock

describe('LoggingPage', () => {
  it('renders a message to select a group when no group is selected', () => {
    mockUseGroup.mockReturnValue({
      selectedGroupId: null,
      groups: [],
      selectedGroup: undefined,
      setSelectedGroupId: vi.fn(),
      isLoading: false,
    })
    mockUseQuery.mockReturnValue({
      isLoading: false,
      data: undefined,
      error: null,
    })

    const view = render(<LoggingPage />)

    expect(view.getByText(/Please select a group to view logs/i)).toBeDefined()
  })

  it('renders loading state when fetching logs', () => {
    mockUseGroup.mockReturnValue({
      selectedGroupId: 'group-1',
      groups: [],
      selectedGroup: undefined,
      setSelectedGroupId: vi.fn(),
      isLoading: false,
    })
    mockUseQuery.mockReturnValue({
      isLoading: true,
      data: undefined,
      error: null,
    })

    const view = render(<LoggingPage />)

    expect(view.getByTestId('loading')).toBeDefined()
  })

  it('renders logs when they are loaded', () => {
    mockUseGroup.mockReturnValue({
      selectedGroupId: 'group-1',
      groups: [],
      selectedGroup: undefined,
      setSelectedGroupId: vi.fn(),
      isLoading: false,
    })

    const mockLogs = [
      {
        id: '1',
        event: 'ban',
        event_display: 'User Banned',
        timestamp: '2023-01-01T12:00:00Z',
        user_name: 'Admin',
        user_id: 123,
        details: {},
      },
    ]

    mockUseQuery.mockReturnValue({
      isLoading: false,
      data: mockLogs,
      error: null,
    })

    const view = render(<LoggingPage />)

    expect(view.getByText('User Banned')).toBeDefined()
    expect(view.getByText(/Admin/i)).toBeDefined()
    expect(view.getByText('(ID: 123)')).toBeDefined()
  })

  it('renders empty state when no logs are found', () => {
    mockUseGroup.mockReturnValue({
      selectedGroupId: 'group-1',
      groups: [],
      selectedGroup: undefined,
      setSelectedGroupId: vi.fn(),
      isLoading: false,
    })
    mockUseQuery.mockReturnValue({
      isLoading: false,
      data: [],
      error: null,
    })

    const view = render(<LoggingPage />)

    expect(
      view.getByText(/No activity logs found for this group/i),
    ).toBeDefined()
  })
})
