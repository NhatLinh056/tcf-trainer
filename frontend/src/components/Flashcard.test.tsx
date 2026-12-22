import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { expect, it, vi } from 'vitest'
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

it('offers a real speaker beside the generated voice, with the credit the licence asks for', async () => {
  const play = vi.fn(() => Promise.resolve())
  const played: string[] = []
  vi.stubGlobal('Audio', class { constructor(src: string) { played.push(src) } play = play })
  const human = { url: '/audio/h-pain.mp3', author: 'Sartus85', licence: 'CC-BY-SA-4.0' }
  render(<Flashcard entry={{ ...entry, audio_url: '/audio/tts.wav', human_audio: human }} onRate={() => {}} />)
  await userEvent.click(screen.getByRole('button', { name: 'Giọng người thật' }))
  expect(played).toEqual(['/audio/h-pain.mp3'])
  expect(screen.getByRole('button', { name: 'Nghe phát âm' })).toBeInTheDocument()
  expect(screen.getByText(/Sartus85/)).toHaveTextContent('Giọng đọc: Sartus85, Lingua Libre')
  expect(screen.getByRole('link', { name: 'CC BY-SA 4.0' }))
    .toHaveAttribute('href', 'https://creativecommons.org/licenses/by-sa/4.0/deed.fr')
  vi.unstubAllGlobals()
})

it('shows no real-speaker button when the word has no recording', () => {
  render(<Flashcard entry={entry} onRate={() => {}} />)
  expect(screen.queryByRole('button', { name: 'Giọng người thật' })).not.toBeInTheDocument()
})

it('supports Space to flip and 1-4 to rate', async () => {
  const ratings: number[] = []
  render(<Flashcard entry={entry} onRate={(r) => ratings.push(r)} />)
  await userEvent.keyboard(' ')
  expect(screen.getByText('kỳ nghỉ phép')).toBeInTheDocument()
  await userEvent.keyboard('3')
  expect(ratings).toEqual([3])
})

it('shows IPA only when provided', () => {
  const { rerender } = render(<Flashcard entry={{ ...entry, ipa: 'kɔ̃ʒe' }} onRate={() => {}} />)
  expect(screen.getByText('/kɔ̃ʒe/')).toBeInTheDocument()
  rerender(<Flashcard entry={{ ...entry, ipa: null }} onRate={() => {}} />)
  expect(screen.queryByText('/kɔ̃ʒe/')).not.toBeInTheDocument()
})
