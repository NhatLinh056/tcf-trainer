import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { expect, it } from 'vitest'
import Flashcard from './Flashcard'

const entry = {
  id: 'vo-1', fr: 'le congé', vi: 'kỳ nghỉ phép', pos: 'noun', gender: 'm', level: 'B1',
  theme: 'travail', example_fr: 'Je prends un congé.', example_vi: 'Tôi nghỉ phép.',
  source: 'content', audio_url: null,
}

it('hides the meaning until the card is flipped, then offers ratings', async () => {
  const ratings: number[] = []
  render(<Flashcard entry={entry} onRate={(r) => ratings.push(r)} />)
  expect(screen.queryByText('kỳ nghỉ phép')).not.toBeInTheDocument()
  await userEvent.click(screen.getByRole('button', { name: 'Lật thẻ' }))
  expect(screen.getByText('kỳ nghỉ phép')).toBeInTheDocument()
  await userEvent.click(screen.getByRole('button', { name: /Nhớ/ }))
  expect(ratings).toEqual([3])
})
