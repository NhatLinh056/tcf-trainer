import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route, Routes } from 'react-router-dom'
import { beforeEach, expect, it, vi } from 'vitest'
import { mockApi, renderWithProviders } from '../test/utils'
import Checkpoint from './Checkpoint'

beforeEach(() => {
  let clock = 20_000_000
  vi.spyOn(Date, 'now').mockImplementation(() => (clock += 1000))
})

const question = (id: string) => ({
  id, section: 'structures', level: 'A2', topic: 't', prompt: `Câu ${id}`,
  options: ['un', 'deux'], format: null, audio_url: null, passage: null,
})

it('answers every question in checkpoint mode, then shows the result', async () => {
  const calls = mockApi({
    'POST /api/units/unit-a2-01/checkpoint/start': () => ({ session_id: 12, unit_id: 'unit-a2-01', question_ids: ['q1', 'q2'] }),
    'GET /api/questions/q1': () => question('q1'),
    'GET /api/questions/q2': () => question('q2'),
    'POST /api/attempts': () => ({ correct: true, answer: 0, explanation_vi: 'secret', transcript: null,
      grammar_note_id: null, section_rating: 260 }),
    'POST /api/units/unit-a2-01/checkpoint': () => ({ score: 1, passed: true, status: 'passed' }),
  })
  renderWithProviders(
    <Routes><Route path="/path/:unitId/checkpoint" element={<Checkpoint />} /></Routes>,
    '/path/unit-a2-01/checkpoint')
  expect(await screen.findByText('Câu q1')).toBeInTheDocument()
  await userEvent.click(screen.getByRole('button', { name: /un$/ }))
  expect(await screen.findByText('Câu q2')).toBeInTheDocument()
  expect(screen.queryByText('secret')).not.toBeInTheDocument()  // no answers while testing
  await userEvent.click(screen.getByRole('button', { name: /deux$/ }))
  expect(await screen.findByText(/Đạt 2\/2/)).toBeInTheDocument()
  const attempts = calls.filter((c) => c.path === '/api/attempts')
  expect(attempts[0].body).toMatchObject({ session_id: 12 })
  expect(attempts.map((c) => (c.body as { mode: string }).mode)).toEqual(['checkpoint', 'checkpoint'])
  expect(calls.find((c) => c.path === '/api/units/unit-a2-01/checkpoint' && c.method === 'POST')?.body)
    .toMatchObject({ session_id: 12, question_ids: ['q1', 'q2'] })
})

it('explains a failed checkpoint', async () => {
  mockApi({
    'POST /api/units/u/checkpoint/start': () => ({ session_id: 12, unit_id: 'u', question_ids: ['q1'] }),
    'GET /api/questions/q1': () => question('q1'),
    'POST /api/attempts': () => ({ correct: false, answer: 1, explanation_vi: '-', transcript: null,
      grammar_note_id: null, section_rating: 240 }),
    'POST /api/units/u/checkpoint': () => ({ score: 0, passed: false, status: 'learning' }),
  })
  renderWithProviders(
    <Routes><Route path="/path/:unitId/checkpoint" element={<Checkpoint />} /></Routes>,
    '/path/u/checkpoint')
  await userEvent.click(await screen.findByRole('button', { name: /un$/ }))
  expect(await screen.findByText(/Chưa đạt 80%/)).toBeInTheDocument()
})

it('reviews every question with the right answer and explanation at the end', async () => {
  mockApi({
    'POST /api/units/u/checkpoint/start': () => ({ session_id: 12, unit_id: 'u', question_ids: ['q1'] }),
    'GET /api/questions/q1': () => question('q1'),
    'POST /api/attempts': () => ({ correct: false, answer: 1, explanation_vi: 'Phải dùng deux.',
      transcript: null, grammar_note_id: null, section_rating: 240 }),
    'POST /api/units/u/checkpoint': () => ({ score: 0, passed: false, status: 'learning' }),
  })
  renderWithProviders(
    <Routes><Route path="/path/:unitId/checkpoint" element={<Checkpoint />} /></Routes>,
    '/path/u/checkpoint')
  await userEvent.click(await screen.findByRole('button', { name: /un$/ }))
  expect(await screen.findByRole('heading', { name: 'Xem lại đáp án' })).toBeInTheDocument()
  expect(screen.getByText('Phải dùng deux.')).toBeInTheDocument()
  expect(screen.getByText('Câu q1')).toBeInTheDocument()
  expect(screen.getByText('deux').closest('li')).toHaveClass('right')
  expect(screen.getByText('un').closest('li')).toHaveClass('wrong')
})
