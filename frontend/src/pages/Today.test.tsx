import { screen } from '@testing-library/react'
import { expect, it } from 'vitest'
import { mockApi, renderWithProviders } from '../test/utils'
import Today from './Today'

it('lists today’s tasks with progress and the countdown', async () => {
  mockApi({
    'GET /api/today': () => ({
      day: '2027-01-10', days_left: 142, streak: 5, thin_sections: ['reading'],
      tasks: [
        { kind: 'listening', title_vi: 'Nghe', planned: 10, done: 4, item_ids: [] },
        { kind: 'structures', title_vi: 'Ngữ pháp', planned: 12, done: 12, item_ids: [] },
      ],
    }),
    'GET /api/stats/summary': () => ({
      listening: { rating: 260, level: 'A2', attempts_14d: 20, accuracy_14d: 0.55 },
      structures: { rating: 330, level: 'B1', attempts_14d: 30, accuracy_14d: 0.7 },
      reading: { rating: 250, level: 'A2', attempts_14d: 0, accuracy_14d: null },
    }),
  })
  renderWithProviders(<Today />)
  expect(await screen.findByText('Còn 142 ngày đến kỳ thi')).toBeInTheDocument()
  expect(screen.getByText(/5 ngày liên tiếp/)).toBeInTheDocument()
  expect(screen.getByRole('link', { name: /Nghe.*4\/10/ })).toHaveAttribute('href', '/practice/listening')
  expect(screen.getByRole('link', { name: /Ngữ pháp.*12\/12/ })).toBeInTheDocument()
  expect(await screen.findByText(/55%/)).toBeInTheDocument()
  expect(screen.getByText(/Bộ đề còn ít bài.*Đọc/)).toBeInTheDocument()
})
