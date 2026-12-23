import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { expect, it } from 'vitest'
import { mockApi, renderWithProviders } from '../test/utils'
import Bookmarks from './Bookmarks'

const ITEMS = [
  {
    question_id: 'st-b2-1',
    section: 'structures',
    level: 'B2',
    topic: 'travail',
    format: null,
    prompt: 'Bien qu’il ___ fatigué, il continue.',
    note: 'Sau bien que luôn là subjonctif',
    day: '2027-01-12',
    grammar_note_id: 'gn-subjonctif',
    grammar_note_title: 'Le subjonctif',
  },
]

it('lists bookmarked questions, edits note, deletes bookmark, and starts practice queue', async () => {
  const calls = mockApi({
    'GET /api/bookmarks': () => ITEMS,
    'PUT /api/questions/st-b2-1/bookmark': () => ({ status: 'bookmarked', note: 'Ghi chú mới' }),
    'DELETE /api/questions/st-b2-1/bookmark': () => null,
    'GET /api/questions/st-b2-1': () => ({
      id: 'st-b2-1', section: 'structures', level: 'B2', topic: 'travail',
      prompt: 'Bien qu’il ___ fatigué, il continue.', options: ['est', 'soit', 'sera', 'était'],
      format: null, audio_url: null, passage: null, bookmarked: true, bookmark_note: 'Ghi chú mới',
    }),
  })
  renderWithProviders(<Bookmarks />)
  expect(await screen.findByText(/Bien qu’il/)).toBeInTheDocument()
  expect(screen.getByText('Sau bien que luôn là subjonctif')).toBeInTheDocument()

  await userEvent.click(screen.getByRole('button', { name: 'Sửa ghi chú' }))
  const box = screen.getByLabelText('Ghi chú cho st-b2-1')
  await userEvent.clear(box)
  await userEvent.type(box, 'Ghi chú mới')
  await userEvent.click(screen.getByRole('button', { name: 'Lưu ghi chú' }))
  await waitFor(() => {
    expect(calls.some((c) => c.method === 'PUT' && c.path === '/api/questions/st-b2-1/bookmark')).toBe(true)
  })

  await userEvent.click(screen.getByRole('button', { name: 'Luyện lại 1 câu đã lưu' }))
  expect(await screen.findByText('Ôn câu đã lưu')).toBeInTheDocument()
  await userEvent.click(screen.getByRole('button', { name: 'Quay lại danh sách' }))

  await userEvent.click(await screen.findByRole('button', { name: 'Bỏ lưu' }))
  await waitFor(() => {
    expect(calls.some((c) => c.method === 'DELETE' && c.path === '/api/questions/st-b2-1/bookmark')).toBe(true)
  })
})

it('filters bookmarks by search text across note and prompt', async () => {
  mockApi({
    'GET /api/bookmarks': () => ITEMS,
  })
  renderWithProviders(<Bookmarks />)
  expect(await screen.findByText(/Bien qu’il/)).toBeInTheDocument()
  const search = screen.getByLabelText('Tìm trong câu đã lưu')
  await userEvent.type(search, 'subjonctif')
  expect(screen.getByText(/Bien qu’il/)).toBeInTheDocument()
  await userEvent.clear(search)
  await userEvent.type(search, 'khong-ton-tai')
  expect(screen.getByText(/Không tìm thấy câu đã lưu/)).toBeInTheDocument()
})
