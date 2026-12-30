import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route, Routes } from 'react-router-dom'
import { expect, it } from 'vitest'
import { mockApi, renderWithProviders } from '../test/utils'
import Placement from './Placement'

const q = (id: string, prompt: string) => ({
  id, section: 'structures', level: 'A2', topic: 't', prompt,
  options: ['un', 'deux', 'trois', 'quatre'], format: null, audio_url: null, passage: null,
})

it('runs the questions without feedback, then shows the levels', async () => {
  const calls = mockApi({
    'GET /api/placement': () => ({ question_ids: ['q1', 'q2'] }),
    'GET /api/questions/q1': () => q('q1', 'Première question'),
    'GET /api/questions/q2': () => q('q2', 'Deuxième question'),
    'POST /api/attempts': () => ({
      correct: true, answer: 0, explanation_vi: 'GIẢI THÍCH', transcript: null,
      grammar_note_id: null, section_rating: 280,
    }),
    'POST /api/placement/complete': () => ({
      listening: { rating: 250, level: 'A2' },
      structures: { rating: 310, level: 'B1' },
      reading: { rating: 250, level: 'A2' },
    }),
  })
  renderWithProviders(<Placement />)

  await userEvent.click(await screen.findByRole('button', { name: 'Bắt đầu' }))
  await screen.findByText('Première question')
  await userEvent.click(screen.getByRole('button', { name: /un$/ }))
  await screen.findByText('Deuxième question')
  expect(screen.queryByText('GIẢI THÍCH')).not.toBeInTheDocument()
  await new Promise((resolve) => setTimeout(resolve, 450)) // a person takes time to read
  await userEvent.click(screen.getByRole('button', { name: /un$/ }))

  await waitFor(() => expect(calls.some((c) => c.path === '/api/placement/complete')).toBe(true))
  expect(await screen.findByText(/Ngữ pháp: B1/)).toBeInTheDocument()
  // Once the levels are set, the answers can be reviewed.
  expect(screen.getByRole('heading', { name: 'Xem lại đáp án' })).toBeInTheDocument()
  expect(screen.getAllByText('GIẢI THÍCH')).toHaveLength(2)
})

it('lets the learner choose a level instead of taking the test', async () => {
  mockApi({ 'GET /api/placement': () => ({ question_ids: ['q1'] }) })
  renderWithProviders(
    <Routes>
      <Route path="/placement" element={<Placement />} />
      <Route path="/onboarding" element={<p>Trang bắt đầu</p>} />
    </Routes>, '/placement')
  await userEvent.click(await screen.findByRole('link', { name: 'Tự chọn trình độ' }))
  expect(await screen.findByText('Trang bắt đầu')).toBeInTheDocument()
})
