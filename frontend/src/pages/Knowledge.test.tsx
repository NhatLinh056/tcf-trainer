import { screen } from '@testing-library/react'
import { expect, it } from 'vitest'
import { mockApi, renderWithProviders } from '../test/utils'
import Knowledge from './Knowledge'

it('lists grammar notes by level in path order, tips and vocabulary themes', async () => {
  mockApi({
    'GET /api/grammar-notes': () => [
      { id: 'gn-articles', level: 'A2', title: 'Les articles', category: 'grammar', unit_ids: ['unit-a2-01'], read: true },
      { id: 'gn-subjonctif', level: 'B1', title: 'Le subjonctif', category: 'grammar', unit_ids: [], read: false },
      { id: 'tip-listening', level: 'B1', title: 'Lire les questions avant', category: 'strategy', unit_ids: [], read: false },
    ],
    'GET /api/vocab/themes': () => [
      { theme: 'travail', level: 'B1', total: 40, learned: 12, known: 5 },
    ],
  })
  renderWithProviders(<Knowledge />)
  const link = await screen.findByRole('link', { name: /Les articles/ })
  expect(link).toHaveAttribute('href', '/knowledge/gn-articles')
  expect(link).toHaveTextContent('Đã học')
  expect(screen.getByRole('heading', { name: /B1/ })).toBeInTheDocument()
  expect(screen.getByText('1/1 bài đã học')).toBeInTheDocument()  // A2 progress
  expect(screen.getByText('0/1 bài đã học')).toBeInTheDocument()  // B1 progress
  // Lessons are numbered in path order across levels.
  expect(link).toHaveTextContent(/^1/)
  expect(screen.getByRole('link', { name: /Le subjonctif/ })).toHaveTextContent(/^2/)
  expect(screen.getByRole('link', { name: /Lire les questions avant/ })).toBeInTheDocument()
  const row = await screen.findByRole('row', { name: /travail/ })
  expect(row).toHaveTextContent('12/40')
  expect(row).toHaveTextContent('5')

  const { default: userEvent } = await import('@testing-library/user-event')
  await userEvent.type(screen.getByLabelText('Tìm bài học hoặc chủ đề'), 'subjonctif')
  expect(screen.getByRole('link', { name: /Le subjonctif/ })).toBeInTheDocument()
  expect(screen.queryByRole('link', { name: /Les articles/ })).not.toBeInTheDocument()
})
