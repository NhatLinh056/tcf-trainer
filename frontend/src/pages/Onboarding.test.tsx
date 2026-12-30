import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { expect, it } from 'vitest'
import { Route, Routes } from 'react-router-dom'
import { mockApi, renderWithProviders } from '../test/utils'
import Onboarding from './Onboarding'

const profile = {
  target_level: 'B1', exam_date: null, daily_minutes: 60, ignore_punct: true,
  ignore_accents: false, placement_done: false, thin_sections: [],
}

it('saves the chosen level and exam date', async () => {
  const calls = mockApi({
    'GET /api/profile': () => profile,
    'PUT /api/profile': (_url, { body }) => ({ ...profile, ...(body as object) }),
  })
  renderWithProviders(<Onboarding />)

  const target = await screen.findByRole('group', { name: 'Trình độ mục tiêu' })
  await userEvent.click(within(target).getByRole('radio', { name: /B2/ }))
  await userEvent.type(screen.getByLabelText('Ngày thi'), '2027-06-01')
  await userEvent.click(screen.getByRole('button', { name: 'Làm bài kiểm tra đầu vào' }))

  const put = calls.find((c) => c.method === 'PUT')
  expect(put?.body).toMatchObject({ target_level: 'B2', exam_date: '2027-06-01' })
})

const pages = (
  <Routes>
    <Route path="/onboarding" element={<Onboarding />} />
    <Route path="/placement" element={<p>Trang kiểm tra</p>} />
    <Route path="/" element={<p>Trang hôm nay</p>} />
  </Routes>
)

it('starts from a chosen level without the test', async () => {
  const calls = mockApi({
    'GET /api/profile': () => profile,
    'PUT /api/profile': (_url, { body }) => ({ ...profile, ...(body as object) }),
    'POST /api/placement/level': () => ({ levels: {}, backup_file: null }),
  })
  renderWithProviders(pages, '/onboarding')

  const current = await screen.findByRole('group', { name: 'Trình độ hiện tại' })
  await userEvent.click(within(current).getByRole('radio', { name: /A2/ }))
  const minutes = screen.getByLabelText('Số phút học mỗi ngày')
  await userEvent.clear(minutes)
  await userEvent.type(minutes, '30')
  await userEvent.click(screen.getByRole('button', { name: 'Bắt đầu học' }))

  expect(await screen.findByText('Trang hôm nay')).toBeInTheDocument()
  expect(calls.find((c) => c.method === 'PUT')?.body).toMatchObject({ daily_minutes: 30 })
  expect(calls.find((c) => c.path === '/api/placement/level')?.body).toMatchObject({ level: 'A2' })
})

it('still offers the test when the level is not known', async () => {
  const calls = mockApi({
    'GET /api/profile': () => profile,
    'PUT /api/profile': (_url, { body }) => ({ ...profile, ...(body as object) }),
  })
  renderWithProviders(pages, '/onboarding')
  await userEvent.click(await screen.findByRole('button', { name: 'Làm bài kiểm tra đầu vào' }))
  await waitFor(() => expect(screen.getByText('Trang kiểm tra')).toBeInTheDocument())
  expect(calls.some((c) => c.path === '/api/placement/level')).toBe(false)
})

it('keeps the saved exam date when the learner comes back to this page', async () => {
  const calls = mockApi({
    'GET /api/profile': () => ({ ...profile, exam_date: '2027-06-01' }),
    'PUT /api/profile': (_url, { body }) => ({ ...profile, ...(body as object) }),
  })
  renderWithProviders(pages, '/onboarding')
  await userEvent.click(await screen.findByRole('button', { name: 'Làm bài kiểm tra đầu vào' }))
  expect(await screen.findByText('Trang kiểm tra')).toBeInTheDocument()
  expect(calls.find((c) => c.method === 'PUT')?.body).toMatchObject({ exam_date: '2027-06-01' })
})
