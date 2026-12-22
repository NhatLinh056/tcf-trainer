import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { expect, it } from 'vitest'
import ListenType from './ListenType'

const entry = {
  id: 'vo-2', fr: "l’hôtel", vi: 'khách sạn', pos: 'noun', gender: 'm', level: 'A2',
  theme: 'voyage', example_fr: null, example_vi: null, source: 'content', audio_url: null,
}

it("treats curly and straight apostrophes as the same", async () => {
  const results: boolean[] = []
  render(<ListenType entry={entry} onResult={(ok) => results.push(ok)} />)
  await userEvent.type(screen.getByLabelText('Từ bạn nghe được'), "l'hôtel")
  await userEvent.click(screen.getByRole('button', { name: 'Kiểm tra' }))
  expect(screen.getByText('Đúng rồi')).toBeInTheDocument()
  await userEvent.click(screen.getByRole('button', { name: 'Tiếp' }))
  expect(results).toEqual([true])
})

it('counts a wrong spelling as forgotten', async () => {
  const results: boolean[] = []
  render(<ListenType entry={entry} onResult={(ok) => results.push(ok)} />)
  await userEvent.type(screen.getByLabelText('Từ bạn nghe được'), 'hotel')
  await userEvent.click(screen.getByRole('button', { name: 'Kiểm tra' }))
  expect(screen.getByText(/l’hôtel/)).toBeInTheDocument()
  await userEvent.click(screen.getByRole('button', { name: 'Tiếp' }))
  expect(results).toEqual([false])
})

it('inserts accented letters from the accent keyboard', async () => {
  render(<ListenType entry={entry} onResult={() => {}} />)
  const input = screen.getByLabelText('Từ bạn nghe được')
  await userEvent.type(input, "l'h")
  await userEvent.click(screen.getByRole('button', { name: 'ô' }))
  await userEvent.type(input, 'tel')
  expect(input).toHaveValue("l'hôtel")
})
