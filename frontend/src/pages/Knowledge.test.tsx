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

it('renders handbook pitfalls-only mode, B1-B2 comparison sheets, and verb reference tab', async () => {
  const { default: userEvent } = await import('@testing-library/user-event')
  mockApi({
    'GET /api/grammar-notes': () => [
      {
        id: 'gn-sub', level: 'B1', title: 'Le subjonctif', category: 'grammar', unit_ids: [],
        read: true, body_md: 'Công thức subjonctif', pitfalls_vi: 'Cấm dùng sau espérer',
        examples: [], pinned: true, personal_note: 'Mẹo nhớ của tôi',
        last_reviewed_day: '2026-11-01', quick_check_count: 1,
      },
    ],
    'GET /api/vocab/themes': () => [],
    'GET /api/practice/conjugation/reference': () => [
      {
        infinitive: 'prendre', meaning_vi: 'lấy, đi (xe)', level: 'A2', aux: 'avoir',
        pp: 'pris', reflexive: false,
        tenses: { present: [{ pronoun: 'je', form: 'prends' }] },
      },
    ],
  })
  renderWithProviders(<Knowledge />)
  await userEvent.click(await screen.findByRole('tab', { name: 'Sổ tay tóm tắt' }))
  await userEvent.click(screen.getByRole('button', { name: 'Chỉ xem bẫy hay gặp' }))
  expect(await screen.findByText('Cấm dùng sau espérer')).toBeInTheDocument()
  expect(screen.queryByText('Công thức subjonctif')).not.toBeInTheDocument()

  await userEvent.click(screen.getByRole('tab', { name: 'Bảng so sánh B1–B2' }))
  expect(await screen.findByRole('heading', { name: 'Subjonctif vs Indicatif' })).toBeInTheDocument()

  await userEvent.click(screen.getByRole('tab', { name: 'Bảng chia động từ' }))
  expect(await screen.findByText('lấy, đi (xe)')).toBeInTheDocument()
  expect(screen.getByRole('link', { name: /Luyện riêng « prendre »/ }))
    .toHaveAttribute('href', '/conjugation?verb=prendre')
})
