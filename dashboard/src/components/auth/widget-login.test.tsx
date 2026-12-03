import { beforeAll, beforeEach, describe, expect, it, vi } from 'vitest'
import { useNavigate, useSearch } from '@tanstack/react-router'
import type { ComponentType } from 'react'
import type * as TestingLibraryReact from '@testing-library/react'
import { useAuth } from '@/lib/auth-context'
import { ensureDom } from '@/components/telegram-editor/__tests__/test-dom'

ensureDom()

// Mock dependencies
vi.mock('@tanstack/react-router', () => ({
  createFileRoute: vi.fn(() => vi.fn((config) => ({ options: config }))),
  useNavigate: vi.fn(),
  useSearch: vi.fn(),
}))

vi.mock('@/lib/auth-context', () => ({
  useAuth: vi.fn(),
}))

vi.mock('@/components/ui/loading', () => ({
  Loading: ({ text }: { text: string }) => (
    <div data-testid="loading">{text}</div>
  ),
}))

let WidgetLoginPage: ComponentType
let render: typeof TestingLibraryReact.render
let waitFor: typeof TestingLibraryReact.waitFor

const mockUseNavigate = useNavigate as ReturnType<typeof vi.fn>
const mockUseSearch = useSearch as ReturnType<typeof vi.fn>
const mockUseAuth = useAuth as ReturnType<typeof vi.fn>

beforeAll(async () => {
  ;({ render, waitFor } = await import('@testing-library/react'))
  const { Route: WidgetLoginRoute } = await import('../../routes/widget-login')
  WidgetLoginPage = (WidgetLoginRoute as any).options.component
})

describe('WidgetLoginPage', () => {
  const mockNavigate = vi.fn()
  const mockLoginWidget = vi.fn()

  beforeEach(() => {
    vi.clearAllMocks()
    mockUseNavigate.mockReturnValue(mockNavigate)
    mockUseAuth.mockReturnValue({
      loginWidget: mockLoginWidget,
      isAuthenticated: false,
    } as any)
  })

  it('should redirect to home if already authenticated', () => {
    mockUseAuth.mockReturnValue({
      loginWidget: mockLoginWidget,
      isAuthenticated: true,
    } as any)
    mockUseSearch.mockReturnValue({} as any)

    render(<WidgetLoginPage />)

    expect(mockNavigate).toHaveBeenCalledWith({ to: '/' })
  })

  it('should call loginWidget with parsed params and navigate home on success', async () => {
    const searchParams = {
      id: '12345',
      first_name: 'John',
      auth_date: '1609459200',
      hash: 'abcdef',
    }
    mockUseSearch.mockReturnValue(searchParams as any)
    mockLoginWidget.mockResolvedValue(undefined)

    render(<WidgetLoginPage />)

    expect(mockLoginWidget).toHaveBeenCalledWith({
      ...searchParams,
      id: 12345,
      auth_date: 1609459200,
    })

    await waitFor(() => {
      expect(mockNavigate).toHaveBeenCalledWith({ to: '/' })
    })
  })

  it('should redirect to login if search params are missing', () => {
    mockUseSearch.mockReturnValue({} as any)

    render(<WidgetLoginPage />)

    expect(mockNavigate).toHaveBeenCalledWith({ to: '/login' })
  })
})
