import { render, screen, within } from '@testing-library/react'
import { expect, it } from 'vitest'
import NoteText from './NoteText'

it('turns bullet lines into a list and bolds a short lead-in before the colon', () => {
  render(<NoteText text={'Diễn tả hành động đã xong.\n• Cấu trúc: avoir / être + phân từ.\n• Dùng être với aller, venir, partir và tất cả các động từ phản thân như se lever: Je me suis levé.\n'} />)
  expect(screen.getByText('Diễn tả hành động đã xong.').tagName).toBe('P')
  const items = within(screen.getByRole('list')).getAllByRole('listitem')
  expect(items).toHaveLength(2)
  expect(within(items[0]).getByText('Cấu trúc').tagName).toBe('STRONG')
  expect(items[0]).toHaveTextContent('Cấu trúc: avoir / être + phân từ.')
  // A long text before the colon is a sentence, not a lead-in.
  expect(items[1].querySelector('strong')).toBeNull()
})
