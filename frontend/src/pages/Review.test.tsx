import { screen } from '@testing-library/react'
import { expect, it } from 'vitest'
import { mockApi, renderWithProviders } from '../test/utils'
import Review from './Review'

const mistake = { level: 'A2', section: 'reading', format: null, topic: 'logement', last_day: '2027-01-01' }

it('puts due cards, the worst mistakes and old lessons on one page', async () => {
  mockApi({
    'GET /api/review-counts': () => ({ vocab: 8, mistakes: 2, bookmarks: 0 }),
    'GET /api/practice/mistakes': () => [
      { ...mistake, question_id: 'a', prompt: 'Une fois ?', wrong_count: 1 },
      { ...mistake, question_id: 'b', prompt: 'Trois fois ?', wrong_count: 3 },
      { ...mistake, question_id: 'c', prompt: 'Pas encore ?', wrong_count: 9, due_day: '2999-01-01' },
    ],
    'GET /api/grammar-notes/refresher': () => ({ stale_note_ids: ['gn-neg'], note_titles: { 'gn-neg': 'La négation' } }),
  })
  renderWithProviders(<Review />, '/review')
  expect(await screen.findByRole('link', { name: 'Ôn 8 thẻ' })).toHaveAttribute('href', '/vocab')
  const first = await screen.findByText('Trois fois ?')
  expect(first.compareDocumentPosition(screen.getByText('Une fois ?'))).toBe(Node.DOCUMENT_POSITION_FOLLOWING)
  expect(screen.queryByText('Pas encore ?')).not.toBeInTheDocument()
  expect(await screen.findByRole('link', { name: /La négation/ })).toBeInTheDocument()
})

it('says so when there is nothing to review', async () => {
  mockApi({
    'GET /api/review-counts': () => ({ vocab: 0, mistakes: 0, bookmarks: 0 }),
    'GET /api/practice/mistakes': () => [],
    'GET /api/grammar-notes/refresher': () => ({ stale_note_ids: [], note_titles: {} }),
  })
  renderWithProviders(<Review />, '/review')
  expect(await screen.findByText(/Hôm nay không có gì cần ôn/)).toBeInTheDocument()
  expect(screen.queryByRole('link', { name: /Ôn \d+ thẻ/ })).not.toBeInTheDocument()
})
