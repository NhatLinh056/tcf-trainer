import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { expect, it, vi } from 'vitest'
import { renderWithProviders } from '../test/utils'
import Settings from './Settings'

const profile = {
  target_level: 'C1', exam_date: '2027-06-01', daily_minutes: 60, ignore_punct: true,
  ignore_accents: false, placement_done: true, thin_sections: ['listening', 'reading'],
}

function stubFetch(restoreStatus: number) {
  vi.stubGlobal('fetch', vi.fn(async (input: Request) => {
    if (input.method === 'POST') {
      return new Response(JSON.stringify({ detail: 'Backup refers to unknown content: x' }), {
        status: restoreStatus, headers: { 'Content-Type': 'application/json' },
      })
    }
    return new Response(JSON.stringify(profile), { headers: { 'Content-Type': 'application/json' } })
  }))
}

it('warns about sections with little content at the target level', async () => {
  stubFetch(200)
  renderWithProviders(<Settings />)
  expect(await screen.findByText(/Nghe, Đọc/)).toBeInTheDocument()
})

it('shows the server message when a restore is rejected', async () => {
  stubFetch(422)
  renderWithProviders(<Settings />)
  const file = new File(['{"version": 2}'], 'backup.json', { type: 'application/json' })
  await userEvent.upload(await screen.findByLabelText('Khôi phục từ file'), file)
  expect(await screen.findByText(/unknown content: x/)).toBeInTheDocument()
})

it('backs up, then reopens the placement test after a confirmation', async () => {
  const { mockApi } = await import('../test/utils')
  const { Route, Routes } = await import('react-router-dom')
  const calls = mockApi({
    'GET /api/profile': () => profile,
    'POST /api/placement/restart': () => ({ backup_file: 'tcf-backup-2026-12-20-081500.json' }),
  })
  renderWithProviders(
    <Routes>
      <Route path="/settings" element={<Settings />} />
      <Route path="/placement" element={<p>Trang kiểm tra đầu vào</p>} />
    </Routes>, '/settings')
  await userEvent.click(await screen.findByRole('button', { name: 'Làm lại bài kiểm tra trình độ' }))
  expect(calls.some((c) => c.path === '/api/placement/restart')).toBe(false)
  await userEvent.click(screen.getByRole('button', { name: 'Sao lưu và bắt đầu' }))
  expect(await screen.findByText('Trang kiểm tra đầu vào')).toBeInTheDocument()
  expect(calls.find((c) => c.path === '/api/placement/restart')?.method).toBe('POST')
})
