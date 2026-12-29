import { screen, within } from '@testing-library/react'
import { expect, it } from 'vitest'
import App from './App'
import { mockApi, renderWithProviders } from './test/utils'

it('shows the server counts in the menu and keeps saved questions out of the to-do colour', async () => {
  const calls = mockApi({
    'GET /api/profile': () => ({
      target_level: 'B1', exam_date: null, daily_minutes: 60, ignore_punct: true, ignore_accents: false,
      placement_done: true, thin_sections: [],
    }),
    'GET /api/review-counts': () => ({ vocab: 20, mistakes: 189, bookmarks: 3 }),
    'GET /api/practice/mistakes': () => [],
  })
  renderWithProviders(<App />, '/mistakes')
  const menu = within(await screen.findByRole('navigation', { name: 'Chính' }))
  expect(await menu.findByLabelText('189 câu cần ôn')).toHaveTextContent('189')
  expect(menu.getByLabelText('20 thẻ đến hạn')).not.toHaveClass('quiet')
  expect(menu.getByLabelText('3 câu đã lưu')).toHaveClass('quiet')
  expect(calls.filter((c) => c.path === '/api/bookmarks')).toHaveLength(0)
})
