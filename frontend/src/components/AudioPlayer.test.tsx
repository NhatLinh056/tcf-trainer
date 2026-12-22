import { fireEvent, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, expect, it, vi } from 'vitest'
import AudioPlayer from './AudioPlayer'

beforeEach(() => {
  localStorage.clear()
  vi.spyOn(HTMLMediaElement.prototype, 'play').mockResolvedValue(undefined)
  vi.spyOn(HTMLMediaElement.prototype, 'pause').mockImplementation(() => {})
})

it('allows a single play at 1x speed in exam mode', async () => {
  const { container } = render(<AudioPlayer src="/audio/a.wav" mode="exam" />)
  const play = screen.getByRole('button', { name: 'Nghe' })
  expect(screen.queryByRole('group', { name: 'Tốc độ phát' })).not.toBeInTheDocument()
  await userEvent.click(play)
  fireEvent.ended(container.querySelector('audio')!)
  expect(screen.getByRole('button', { name: 'Đã nghe' })).toBeDisabled()
  expect(container.querySelector('audio')!.playbackRate).toBe(1)
})

it('offers replay and persisted multi-speed controls in practice mode', async () => {
  const { container, unmount } = render(<AudioPlayer src="/audio/a.wav" mode="practice" />)
  await userEvent.click(screen.getByRole('button', { name: 'Nghe' }))
  fireEvent.ended(container.querySelector('audio')!)
  expect(screen.getByRole('button', { name: 'Nghe lại' })).toBeEnabled()
  await userEvent.click(screen.getByRole('button', { name: '0.75×' }))
  expect(container.querySelector('audio')!.playbackRate).toBe(0.75)
  await userEvent.click(screen.getByRole('button', { name: '1.15×' }))
  expect(container.querySelector('audio')!.playbackRate).toBe(1.15)
  unmount()

  const remounted = render(<AudioPlayer src="/audio/b.wav" mode="practice" />)
  expect(remounted.container.querySelector('audio')!.playbackRate).toBe(1.15)
})

it('explains how to create missing audio', () => {
  render(<AudioPlayer src={null} mode="practice" />)
  expect(screen.getByText(/scripts\/import.ps1/)).toBeInTheDocument()
})

it('recovers instead of locking the button when playback fails', async () => {
  vi.spyOn(HTMLMediaElement.prototype, 'play').mockRejectedValueOnce(new Error('blocked'))
  render(<AudioPlayer src="/audio/a.wav" mode="exam" />)
  await userEvent.click(screen.getByRole('button', { name: 'Nghe' }))
  expect(await screen.findByRole('alert')).toHaveTextContent('Không phát được âm thanh')
  expect(screen.getByRole('button', { name: 'Nghe' })).toBeEnabled()
})

it('supports pause, resume and rewind in practice mode', async () => {
  const { container } = render(<AudioPlayer src="/audio/a.wav" mode="practice" />)
  const audio = container.querySelector('audio')!
  await userEvent.click(screen.getByRole('button', { name: 'Nghe' }))
  audio.currentTime = 12
  await userEvent.click(screen.getByRole('button', { name: '-5s' }))
  expect(audio.currentTime).toBe(7)
  await userEvent.click(screen.getByRole('button', { name: 'Tạm dừng' }))
  expect(screen.getByRole('button', { name: 'Tiếp tục' })).toBeEnabled()
  await userEvent.click(screen.getByRole('button', { name: 'Tiếp tục' }))
  expect(audio.currentTime).toBe(7)
})
