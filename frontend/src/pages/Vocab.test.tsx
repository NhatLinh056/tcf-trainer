import { fireEvent, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { expect, it } from 'vitest'
import { mockApi, renderWithProviders } from '../test/utils'
import Vocab from './Vocab'

it('opens new words from Today and switches to review after learning', async () => {
  mockApi({
    'GET /api/today': () => ({
      day: '2027-01-10', streak: 0, days_left: null, thin_sections: [],
      tasks: [{ kind: 'vocab_new', title_vi: 'Học từ mới', planned: 2, done: 1,
        item_ids: ['vo-1', 'vo-2'], remaining_ids: ['vo-1'] }],
    }),
    'POST /api/vocab/learn': () => [],
    'GET /api/vocab/review': () => [],
  })
  renderWithProviders(<Vocab />, '/vocab?tab=new')
  expect(screen.getByRole('tab', { name: 'Từ mới', selected: true })).toBeInTheDocument()
  await userEvent.click(await screen.findByRole('button', { name: 'Học 1 từ mới hôm nay' }))
  expect(await screen.findByRole('tab', { name: 'Ôn tập', selected: true })).toBeInTheDocument()
})

const words = Array.from({ length: 51 }, (_, i) => ({
  id: `pv-${i}`, fr: `mot${i}`, vi: 'từ', source: 'personal', level: 'B1', theme: 'personnel',
  pos: 'noun', gender: null, example_fr: null, example_vi: null, audio_url: null, human_audio: null,
}))

function entries(url: URL, items: typeof words) {
  const start = (Number(url.searchParams.get('page') ?? 1) - 1) * 50
  const filtered = items.filter((word) => word.fr.includes(url.searchParams.get('q') ?? ''))
  return { total: filtered.length, items: filtered.slice(start, start + 50) }
}

async function openBook() {
  renderWithProviders(<Vocab />, '/vocab')
  await userEvent.click(screen.getByRole('tab', { name: 'Sổ từ' }))
}

it('returns to the first page when filtering', async () => {
  mockApi({ 'GET /api/vocab/review': () => [], 'GET /api/vocab/entries': (url) => entries(url, words) })
  await openBook()
  await userEvent.click(await screen.findByRole('button', { name: 'Trang sau' }))
  expect(await screen.findByText('mot50')).toBeInTheDocument()
  expect(screen.getByRole('button', { name: 'Trang sau' })).toBeDisabled()
  await userEvent.type(screen.getByLabelText('Tìm từ'), '9')
  expect(await screen.findByText('mot9')).toBeInTheDocument()
})

it('returns to page one after deleting the only word on page two', async () => {
  const items = [...words]
  mockApi({
    'GET /api/vocab/review': () => [],
    'GET /api/vocab/entries': (url) => entries(url, items),
    'DELETE /api/vocab/personal/pv-50': () => { items.pop(); return null },
  })
  await openBook()
  await userEvent.click(await screen.findByRole('button', { name: 'Trang sau' }))
  await userEvent.click(await screen.findByRole('button', { name: 'Xoá' }))
  expect(await screen.findByText('mot0')).toBeInTheDocument()
  expect(await screen.findByText('50 từ')).toBeInTheDocument()
})

it('reports a failed word list request', async () => {
  mockApi({ 'GET /api/vocab/review': () => [] })
  await openBook()
  expect(await screen.findByRole('alert')).toHaveTextContent('404')
})

it('keeps the row visible and reports a failed delete', async () => {
  mockApi({ 'GET /api/vocab/review': () => [], 'GET /api/vocab/entries': () => ({ total: 1, items: [words[0]] }) })
  await openBook()
  await userEvent.click(await screen.findByRole('button', { name: 'Xoá' }))
  expect(await screen.findByRole('alert')).toHaveTextContent('404')
  expect(screen.getByText('mot0')).toBeInTheDocument()
})

it('shows IPA and lets the learner generate audio for a personal word', async () => {
  const entry = { ...words[0], ipa: 'mɔ' }
  const calls = mockApi({
    'GET /api/vocab/review': () => [],
    'GET /api/vocab/entries': () => ({ total: 1, items: [entry] }),
    'POST /api/vocab/personal/pv-0/audio': () => ({ ...entry, audio_url: '/audio/pv-0.wav' }),
  })
  await openBook()
  expect(await screen.findByText('/mɔ/')).toBeInTheDocument()
  await userEvent.click(screen.getByRole('button', { name: 'Tạo giọng' }))
  expect(calls.some((c) => c.method === 'POST' && c.path === '/api/vocab/personal/pv-0/audio')).toBe(true)
  expect(screen.getByRole('link', { name: 'Xuất Anki (.tsv)' }))
    .toHaveAttribute('href', '/api/vocab/export?format=tsv')
  expect(screen.getByRole('link', { name: 'Xuất CSV' }))
    .toHaveAttribute('href', '/api/vocab/export?format=csv')
})

const card = (id: string, fr: string) => ({
  due: '2027-01-10T00:00:00Z',
  entry: { ...words[0], id, fr, source: 'content', ipa: null },
})

it('grades a card once when the key is pressed twice', async () => {
  const calls = mockApi({
    'GET /api/vocab/review': () => [card('vo-1', 'le stage'), card('vo-2', 'la grève')],
    'POST /api/vocab/review': () => ({ next_due: '2027-01-14T00:00:00Z' }),
  })
  renderWithProviders(<Vocab />, '/vocab')
  await userEvent.click(await screen.findByRole('button', { name: 'Lật thẻ' }))
  fireEvent.keyDown(window, { key: '3' })
  fireEvent.keyDown(window, { key: '3' })
  expect(await screen.findByText('la grève')).toBeInTheDocument()
  expect(screen.getByText('1 thẻ đến hạn')).toBeInTheDocument()
  expect(calls.filter((c) => c.method === 'POST').map((c) => c.body))
    .toEqual([expect.objectContaining({ entry_id: 'vo-1', rating: 3 })])
})

it('lets the learner grade again after a failed save', async () => {
  let fail = true
  const calls = mockApi({
    'GET /api/vocab/review': () => [card('vo-1', 'le stage')],
    'POST /api/vocab/review': () => {
      if (fail) throw new Error('mất mạng')
      return { next_due: '2027-01-14T00:00:00Z' }
    },
  })
  renderWithProviders(<Vocab />, '/vocab')
  await userEvent.click(await screen.findByRole('button', { name: 'Lật thẻ' }))
  await userEvent.click(screen.getByRole('button', { name: /^Nhớ/ }))
  expect(await screen.findByText('mất mạng')).toBeInTheDocument()
  fail = false
  await userEvent.click(screen.getByRole('button', { name: /^Nhớ/ }))
  expect(await screen.findByText(/Hết thẻ đến hạn/)).toBeInTheDocument()
  expect(calls.filter((c) => c.method === 'POST')).toHaveLength(2)
})
