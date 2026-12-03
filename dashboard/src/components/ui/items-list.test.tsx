import { cleanup, render, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'
import { afterEach, expect, it } from 'vitest'
import { ItemsList } from './items-list'

afterEach(cleanup)

it('keeps row state across parent renders with inline render callbacks', async () => {
  function Counter({ label }: { label: string }) {
    const [count, setCount] = useState(0)
    return (
      <span onClick={() => setCount(count + 1)}>
        {label} {count}
      </span>
    )
  }

  function Parent({ label }: { label: string }) {
    return (
      <ItemsList
        items={['row']}
        getItemId={(item) => item}
        renderItem={() => <Counter label={label} />}
      />
    )
  }

  const user = userEvent.setup()
  const view = render(<Parent label="Before" />)
  const list = within(view.container)

  await user.click(list.getByText('Before 0'))
  expect(list.getByText('Before 1')).toBeTruthy()

  view.rerender(<Parent label="After" />)
  expect(list.getByText('After 1')).toBeTruthy()
})
