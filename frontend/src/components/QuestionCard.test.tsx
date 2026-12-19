import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, expect, it, vi } from 'vitest'
import { mockApi, renderWithProviders } from '../test/utils'
import QuestionCard from './QuestionCard'

// Space every clock reading 1 s apart so answers in different tests never look like a double-click.
beforeEach(() => {
  let clock = 10_000_000
  vi.spyOn(Date, 'now').mockImplementation(() => (clock += 1000))
})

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

it('ignores a click that lands right after the previous answer', async () => {
  const { fireEvent } = await import('@testing-library/react')
  const now = vi.spyOn(Date, 'now').mockReturnValue(5_000_000)
  const calls = mockApi({
    'GET /api/questions/st-b1-0001': () => question,
    'GET /api/questions/st-b1-0002': () => ({ ...question, id: 'st-b1-0002' }),
    'POST /api/attempts': () => ({
      correct: true, answer: 1, explanation_vi: '-', transcript: null,
      grammar_note_id: null, section_rating: 300,
    }),
  })
  const posts = () => calls.filter((c) => c.method === 'POST').length
  const first = renderWithProviders(
    <QuestionCard questionId="st-b1-0001" mode="placement" onNext={() => {}} />,
  )
  fireEvent.click(await screen.findByRole('button', { name: /viennes$/ }))
  await waitFor(() => expect(posts()).toBe(1))
  first.unmount()

  renderWithProviders(<QuestionCard questionId="st-b1-0002" mode="placement" onNext={() => {}} />)
  const option = await screen.findByRole('button', { name: /viennes$/ })
  now.mockReturnValue(5_000_100) // the second click of a double-click
  fireEvent.click(option)
  await new Promise((resolve) => setTimeout(resolve, 50))
  expect(posts()).toBe(1)

  now.mockReturnValue(5_000_600)
  fireEvent.click(option)
  await waitFor(() => expect(posts()).toBe(2))
})

it('reports a wrong question after answering', async () => {
  const calls = mockApi({
    'GET /api/questions/st-b1-0001': () => question,
    'POST /api/attempts': () => ({
      correct: true, answer: 1, explanation_vi: 'x', transcript: null,
      grammar_note_id: null, section_rating: 240,
    }),
    'POST /api/questions/st-b1-0001/flag': () => ({ status: 'flagged' }),
  })
  renderWithProviders(<QuestionCard questionId="st-b1-0001" mode="practice" onNext={() => {}} />)
  await userEvent.click(await screen.findByRole('button', { name: /viennes$/ }))
  await userEvent.click(await screen.findByRole('button', { name: 'Báo lỗi câu này' }))
  await userEvent.type(screen.getByLabelText('Lỗi gì?'), 'Hai đáp án đều đúng')
  await userEvent.click(screen.getByRole('button', { name: 'Gửi báo lỗi' }))
  expect(await screen.findByText(/Đã báo lỗi/)).toBeInTheDocument()
  expect(calls.find((c) => c.path.endsWith('/flag'))?.body).toMatchObject({ reason: 'Hai đáp án đều đúng' })
})
