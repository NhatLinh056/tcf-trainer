import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route, Routes } from 'react-router-dom'
import { expect, it } from 'vitest'
import { mockApi, renderWithProviders } from '../test/utils'
import Path from './Path'

const unit = (id: string, level: string, order: number, status: string, best: number | null = null) => ({
  id, level, order, title_vi: `Unit ${id}`, theme: 'travail', grammar_note_ids: ['gn-a'],
  format_focus: null, status, best_score: best,
})

it('shows units by level with status, pace warning and opens a checkpoint', async () => {
  mockApi({
    'GET /api/path': () => ({
      start_level: 'A2', target_level: 'B1',
      units: [unit('a', 'A2', 1, 'done', 0.9), unit('b', 'A2', 2, 'current'),
        unit('c', 'B1', 1, 'locked')],
      pace: { units_left: 2, weeks_left: 0.5, per_week: 4, warning: 'Cần khoảng 4 unit mỗi tuần.' },
    }),
    'GET /api/grammar-notes': () => [
      { id: 'gn-a', level: 'A2', title: 'Les articles', category: 'grammar', unit_ids: [], read: false },
    ],
  })
  renderWithProviders(
    <Routes>
      <Route path="/path" element={<Path />} />
      <Route path="/path/:unitId/checkpoint" element={<p>trang kiểm tra</p>} />
    </Routes>, '/path')
  expect(await screen.findByRole('heading', { name: 'A2' })).toBeInTheDocument()
  expect(screen.getByRole('heading', { name: 'B1' })).toBeInTheDocument()
  expect(screen.getByText('Cần khoảng 4 unit mỗi tuần.')).toBeInTheDocument()
  expect(screen.getByText(/Đã xong.*90/)).toBeInTheDocument()
  expect(screen.getByText('Chưa mở')).toBeInTheDocument()
  expect(screen.getByRole('link', { name: 'Les articles' })).toHaveAttribute('href', '/knowledge/gn-a')
  await userEvent.click(screen.getByRole('link', { name: 'Làm bài kiểm tra' }))
  expect(await screen.findByText('trang kiểm tra')).toBeInTheDocument()
})

it('offers to skip a unit below the start level', async () => {
  mockApi({
    'GET /api/path': () => ({
      start_level: 'B1', target_level: 'B1',
      units: [unit('a', 'A2', 1, 'skippable'), unit('c', 'B1', 1, 'current')],
      pace: { units_left: 1, weeks_left: null, per_week: null, warning: null },
    }),
    'GET /api/grammar-notes': () => [],
  })
  renderWithProviders(<Routes><Route path="/path" element={<Path />} /></Routes>, '/path')
  expect(await screen.findByRole('link', { name: 'Kiểm tra để bỏ qua' }))
    .toHaveAttribute('href', '/path/a/checkpoint')
})
