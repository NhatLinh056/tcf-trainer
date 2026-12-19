import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { expect, it } from 'vitest'
import AccentKeyboard from './AccentKeyboard'

it('inserts lower and upper case accented letters', async () => {
  const typed: string[] = []
  render(<AccentKeyboard onInsert={(c) => typed.push(c)} />)
  await userEvent.click(screen.getByRole('button', { name: 'é' }))
  await userEvent.click(screen.getByRole('button', { name: 'Chữ hoa' }))
  await userEvent.click(screen.getByRole('button', { name: 'Ç' }))
  expect(typed).toEqual(['é', 'Ç'])
})
