import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { expect, it } from 'vitest'
import { mockApi, renderWithProviders } from '../test/utils'
import QuestionCard from './QuestionCard'

const question = {
  id: 'st-b1-0001', section: 'structures', level: 'B1', topic: 'subjonctif',
  prompt: "Il faut que tu ___ à l'heure.", options: ['viens', 'viennes', 'venir', 'viendras'],
  format: null, audio_url: null, passage: null,
}

it('shows the result and explanation after answering', async () => {
  const calls = mockApi({
    'GET /api/questions/st-b1-0001': () => question,
    'POST /api/attempts': () => ({
      correct: false, answer: 1, explanation_vi: 'Sau "il faut que" dùng subjonctif.',
      transcript: null, grammar_note_id: null, section_rating: 240,
    }),
  })
  renderWithProviders(<QuestionCard questionId="st-b1-0001" mode="practice" onNext={() => {}} />)

  await userEvent.click(await screen.findByRole('button', { name: /viens$/ }))
  expect(await screen.findByText(/dùng subjonctif/)).toBeInTheDocument()
  expect(screen.getByText('Chưa đúng')).toBeInTheDocument()
  expect(calls.find((c) => c.method === 'POST')?.body).toMatchObject({
    question_id: 'st-b1-0001', chosen: 0, mode: 'practice',
  })
})

it('hides feedback in placement mode', async () => {
  mockApi({
    'GET /api/questions/st-b1-0001': () => question,
    'POST /api/attempts': () => ({
      correct: true, answer: 1, explanation_vi: 'secret', transcript: null,
      grammar_note_id: null, section_rating: 300,
    }),
  })
  let next = 0
  renderWithProviders(
    <QuestionCard questionId="st-b1-0001" mode="placement" onNext={() => { next += 1 }} />,
  )
  await userEvent.click(await screen.findByRole('button', { name: /viennes$/ }))
  await waitFor(() => expect(next).toBe(1))
  expect(screen.queryByText('secret')).not.toBeInTheDocument()
})
