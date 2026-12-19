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
