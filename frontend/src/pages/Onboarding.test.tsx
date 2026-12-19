import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { expect, it } from 'vitest'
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

  await userEvent.click(await screen.findByRole('radio', { name: /B2/ }))
  await userEvent.type(screen.getByLabelText('Ngày thi'), '2027-06-01')
  await userEvent.click(screen.getByRole('button', { name: 'Làm bài kiểm tra đầu vào' }))

  const put = calls.find((c) => c.method === 'PUT')
  expect(put?.body).toMatchObject({ target_level: 'B2', exam_date: '2027-06-01' })
})
