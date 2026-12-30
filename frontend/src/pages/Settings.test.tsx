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

it('hides the saved thin-section warning when switching to an unsaved target level', async () => {
  stubFetch(200)
  renderWithProviders(<Settings />)
  expect(await screen.findByText(/Nghe, Đọc/)).toBeInTheDocument()
  await userEvent.selectOptions(screen.getByLabelText('Trình độ mục tiêu'), 'B1')
  expect(screen.queryByText(/Nghe, Đọc/)).not.toBeInTheDocument()
})

it('lists flagged questions and lets the learner unflag one', async () => {
  const { mockApi } = await import('../test/utils')
  let flags = [{
    question_id: 'st-b1-0099', section: 'structures', level: 'B1',
    prompt: 'Câu lỗi mẫu', reason: 'Đáp án trùng', day: '2027-01-10',
  }]
  const calls = mockApi({
    'GET /api/profile': () => profile,
    'GET /api/questions/flags': () => flags,
    'DELETE /api/questions/st-b1-0099/flag': () => { flags = []; return null },
  })
  renderWithProviders(<Settings />)
  expect(await screen.findByText('Câu lỗi mẫu')).toBeInTheDocument()
  expect(screen.getByText(/Đáp án trùng/)).toBeInTheDocument()
  await userEvent.click(screen.getByRole('button', { name: 'Gỡ báo lỗi' }))
  expect(await screen.findByText(/Hiện không có câu nào đang bị báo lỗi/)).toBeInTheDocument()
  expect(calls.some((c) => c.method === 'DELETE' && c.path === '/api/questions/st-b1-0099/flag')).toBe(true)
})

it('shows multi-user space sync card and switches profile by space code', async () => {
  const { mockApi } = await import('../test/utils')
  const calls = mockApi({
    'GET /api/profile': () => profile,
    'GET /api/spaces/current': () => ({ multi_user: true, space_id: 'u_aaaabbbb11' }),
    'POST /api/spaces/switch': () => ({ multi_user: true, space_id: 'u_ccccdddd22' }),
  })
  renderWithProviders(<Settings />)
  expect(await screen.findByText('u_aaaabbbb11')).toBeInTheDocument()
  await userEvent.type(screen.getByLabelText('Mã hồ sơ từ thiết bị khác'), 'u_ccccdddd22')
  await userEvent.click(screen.getByRole('button', { name: 'Mở hồ sơ' }))
  expect(calls.find((c) => c.path === '/api/spaces/switch')?.body)
    .toMatchObject({ space_id: 'u_ccccdddd22' })
})

it('picks a theme by the light it suits and marks the chosen one', async () => {
  stubFetch(200)
  renderWithProviders(<Settings />)
  const warm = await screen.findByRole('button', { name: /^Ấm/ })
  await userEvent.click(warm)
  expect(warm).toHaveAttribute('aria-pressed', 'true')
  expect(document.documentElement.dataset.theme).toBe('sepia')
  expect(screen.getByRole('button', { name: /^Sáng/ })).toHaveAttribute('aria-pressed', 'false')
})

it('changes the current level without the test', async () => {
  const { mockApi } = await import('../test/utils')
  const calls = mockApi({
    'GET /api/profile': () => profile,
    'POST /api/placement/level': () => ({ levels: {}, backup_file: 'b.json' }),
  })
  renderWithProviders(<Settings />)
  const change = await screen.findByRole('button', { name: 'Đổi trình độ' })
  expect(change).toBeDisabled()
  await userEvent.selectOptions(screen.getByLabelText('Trình độ hiện tại'), 'B1')
  await userEvent.click(change)
  expect(calls.find((c) => c.path === '/api/placement/level')?.body).toMatchObject({ level: 'B1' })
})

it('sends the local day with the settings, so the plan of the day follows the minutes', async () => {
  const urls: string[] = []
  const { mockApi } = await import('../test/utils')
  mockApi({
    'GET /api/profile': () => profile,
    'PUT /api/profile': (url, { body }) => {
      urls.push(url.search)
      return { ...profile, ...(body as object) }
    },
  })
  renderWithProviders(<Settings />)
  await userEvent.click(await screen.findByRole('button', { name: 'Lưu cài đặt' }))
  expect(urls[0]).toMatch(/^\?day=\d{4}-\d{2}-\d{2}$/)
})
