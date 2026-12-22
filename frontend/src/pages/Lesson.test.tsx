import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route, Routes } from 'react-router-dom'
import { beforeEach, expect, it, vi } from 'vitest'
import { mockApi, renderWithProviders } from '../test/utils'
import Lesson from './Lesson'

beforeEach(() => {
  let clock = 10_000_000
  vi.spyOn(Date, 'now').mockImplementation(() => (clock += 1000))
})

const note = {
  id: 'gn-x', level: 'B1', title: 'Le subjonctif', body_md: 'Sau il faut que dùng subjonctif.',
  category: 'grammar', pitfalls_vi: 'Đừng dùng subjonctif sau espérer.',
  examples: [{ fr: 'Il faut que tu viennes.', vi: 'Bạn phải đến.', audio_url: '/audio/k1.wav' }],
  quick_check_ids: ['gn-x-qc-1'],
}
const question = {
  id: 'gn-x-qc-1', section: 'structures', level: 'B1', topic: 'gn-x', prompt: 'Il faut que tu ___.',
  options: ['viens', 'viennes'], format: 'quick_check', audio_url: null, passage: null,
}

function renderLesson() {
  renderWithProviders(
    <Routes><Route path="/knowledge/:noteId" element={<Lesson />} /></Routes>, '/knowledge/gn-x')
}

it('shows the lesson, plays an example, runs the quick check, then marks it done', async () => {
  const calls = mockApi({
    'GET /api/grammar-notes/gn-x': () => note,
    'GET /api/questions/gn-x-qc-1': () => question,
    'POST /api/attempts': () => ({ correct: true, answer: 1, explanation_vi: 'Đúng.', transcript: null,
      grammar_note_id: null, section_rating: 300 }),
    'POST /api/lessons/gn-x/done': () => ({ note_id: 'gn-x', started_unit_id: null }),
  })
  const plays: string[] = []
  HTMLMediaElement.prototype.play = function (this: HTMLMediaElement) {
    plays.push(this.src)
    return Promise.resolve()
  }
  renderLesson()
  expect(await screen.findByText('Sau il faut que dùng subjonctif.')).toBeInTheDocument()
  expect(screen.getByText('Đừng dùng subjonctif sau espérer.')).toBeInTheDocument()
  await userEvent.click(screen.getByRole('button', { name: 'Nghe: Il faut que tu viennes.' }))
  expect(plays[0]).toContain('/audio/k1.wav')

  await userEvent.click(await screen.findByRole('button', { name: /B viennes$/ }))
  await userEvent.click(await screen.findByRole('button', { name: 'Câu tiếp' }))
  expect(await screen.findByText('Đã học xong bài này.')).toBeInTheDocument()
  await waitFor(() => expect(calls.some((c) => c.path === '/api/lessons/gn-x/done')).toBe(true))
  expect(calls.filter((c) => c.path === '/api/lessons/gn-x/done')).toHaveLength(1)
})

it('marks a lesson without quick checks done on request', async () => {
  const calls = mockApi({
    'GET /api/grammar-notes/gn-x': () => ({ ...note, quick_check_ids: [], examples: [] }),
    'POST /api/lessons/gn-x/done': () => ({ note_id: 'gn-x', started_unit_id: null }),
  })
  renderLesson()
  await userEvent.click(await screen.findByRole('button', { name: 'Đánh dấu đã học' }))
  expect(await screen.findByText('Đã học xong bài này.')).toBeInTheDocument()
  expect(calls.find((c) => c.path === '/api/lessons/gn-x/done')?.body).toMatchObject({ day: expect.any(String) })
})
