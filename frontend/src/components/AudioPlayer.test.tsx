import { fireEvent, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, expect, it, vi } from 'vitest'
import AudioPlayer from './AudioPlayer'

beforeEach(() => {
  vi.spyOn(HTMLMediaElement.prototype, 'play').mockResolvedValue(undefined)
  vi.spyOn(HTMLMediaElement.prototype, 'pause').mockImplementation(() => {})
})

it('allows a single play in exam mode', async () => {
  const { container } = render(<AudioPlayer src="/audio/a.wav" mode="exam" />)
  const play = screen.getByRole('button', { name: 'Nghe' })
  await userEvent.click(play)
  fireEvent.ended(container.querySelector('audio')!)
  expect(screen.getByRole('button', { name: 'Đã nghe' })).toBeDisabled()
})

it('offers replay and slow speed in practice mode', async () => {
  const { container } = render(<AudioPlayer src="/audio/a.wav" mode="practice" />)
  await userEvent.click(screen.getByRole('button', { name: 'Nghe' }))
  fireEvent.ended(container.querySelector('audio')!)
  expect(screen.getByRole('button', { name: 'Nghe lại' })).toBeEnabled()
  await userEvent.click(screen.getByRole('button', { name: 'Chậm 0.8×' }))
  expect(container.querySelector('audio')!.playbackRate).toBe(0.8)
})

it('explains how to create missing audio', () => {
  render(<AudioPlayer src={null} mode="practice" />)
  expect(screen.getByText(/scripts\/import.ps1/)).toBeInTheDocument()
})
