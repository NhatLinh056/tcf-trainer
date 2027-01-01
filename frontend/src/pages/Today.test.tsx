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

it('shows the current unit, links the lesson task and logs outside listening', async () => {
  const { default: userEvent } = await import('@testing-library/user-event')
  const calls = mockApi({
    'GET /api/today': () => ({
      day: '2027-01-10', days_left: null, streak: 0, thin_sections: [],
      tasks: [
        { kind: 'lesson', title_vi: 'Học bài: Le présent, Le subjonctif', planned: 2, done: 1,
          item_ids: ['gn-present', 'gn-subjonctif'], remaining_ids: ['gn-subjonctif'] },
        { kind: 'vocab_new', title_vi: 'Học từ mới', planned: 1, done: 0, item_ids: ['vo-1'] },
      ],
    }),
    'GET /api/stats/summary': () => ({
      listening: { rating: 260, level: 'A2', attempts_14d: 0, accuracy_14d: null },
      structures: { rating: 260, level: 'A2', attempts_14d: 0, accuracy_14d: null },
      reading: { rating: 260, level: 'A2', attempts_14d: 0, accuracy_14d: null },
    }),
    'GET /api/path': () => ({
      start_level: 'B1', target_level: 'B1',
      units: [{ id: 'unit-b1-08', level: 'B1', order: 8, title_vi: 'Subjonctif sau il faut que',
        theme: 'santé', grammar_note_ids: ['gn-present', 'gn-subjonctif'], format_focus: null, status: 'current', best_score: null }],
      pace: { units_left: 5, weeks_left: 10, per_week: 0.5, warning: null },
    }),
    'POST /api/external-listening': () => ({ id: 1 }),
  })
  renderWithProviders(<Today />)
  expect(await screen.findByRole('link', { name: /Học bài: Le présent, Le subjonctif/ }))
    .toHaveAttribute('href', '/knowledge/gn-subjonctif')
  expect(screen.getByRole('link', { name: /Học từ mới/ })).toHaveAttribute('href', '/vocab?tab=new')
  expect(await screen.findByText('Subjonctif sau il faut que')).toBeInTheDocument()
  expect(screen.getByRole('link', { name: /RFI/ })).toHaveAttribute('href', 'https://francaisfacile.rfi.fr/')
  const minutes = screen.getByLabelText('Số phút')
  await userEvent.clear(minutes)
  await userEvent.type(minutes, '20')
  await userEvent.click(screen.getByRole('button', { name: 'Ghi lại' }))
  expect(await screen.findByText('Đã ghi 20 phút nghe.')).toBeInTheDocument()
  expect(calls.find((c) => c.path === '/api/external-listening')?.body)
    .toMatchObject({ minutes: 20, source: 'RFI' })
})

it('regenerates today plan when clicking Đổi bài mới', async () => {
  const { default: userEvent } = await import('@testing-library/user-event')
  const calls = mockApi({
    'GET /api/today': () => ({
      day: '2027-01-10', days_left: 50, streak: 1, thin_sections: [],
      tasks: [{ kind: 'structures', title_vi: 'Ngữ pháp', planned: 5, done: 1, item_ids: ['q1'] }],
    }),
    'POST /api/today/regenerate': () => ({
      day: '2027-01-10', days_left: 50, streak: 1, thin_sections: [],
      tasks: [{ kind: 'structures', title_vi: 'Ngữ pháp', planned: 5, done: 1, item_ids: ['q2'] }],
    }),
    'GET /api/stats/summary': () => ({
      listening: { rating: 260, level: 'A2', attempts_14d: 0, accuracy_14d: null },
      structures: { rating: 260, level: 'A2', attempts_14d: 0, accuracy_14d: null },
      reading: { rating: 260, level: 'A2', attempts_14d: 0, accuracy_14d: null },
    }),
  })
  renderWithProviders(<Today />)
  await userEvent.click(await screen.findByRole('button', { name: 'Đổi bài mới' }))
  expect(calls.some((c) => c.method === 'POST' && c.path === '/api/today/regenerate')).toBe(true)
})

it('leads to the review of mistakes, the unit test and the suggested exam', async () => {
  mockApi({
    'GET /api/today': () => ({
      day: '2027-01-10', days_left: 20, streak: 0, thin_sections: [], exam_suggestion: 'MIX',
      tasks: [
        { kind: 'mistakes', title_vi: 'Ôn lại câu sai', planned: 12, done: 0, minutes: 12, item_ids: ['a'] },
        { kind: 'checkpoint', title_vi: 'Kiểm tra unit: Le passé', planned: 1, done: 0, minutes: 10, item_ids: ['unit-a2-03'] },
      ],
    }),
    'GET /api/profile': () => ({ target_level: 'B1', exam_date: null, daily_minutes: 60, placement_done: true }),
  })
  renderWithProviders(<Today />)
  expect(await screen.findByRole('link', { name: /Ôn lại câu sai/ })).toHaveAttribute('href', '/mistakes?today=1')
  expect(screen.getByRole('link', { name: /Kiểm tra unit/ })).toHaveAttribute('href', '/path/unit-a2-03/checkpoint')
  expect(screen.getByText('Đề trộn')).toBeInTheDocument()
  expect(await screen.findByText(/Còn khoảng 22 phút/)).toBeInTheDocument()
})
