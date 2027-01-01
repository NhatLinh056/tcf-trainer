import { act, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { mockApi, renderWithProviders } from '../test/utils'
import Exam from './Exam'

beforeEach(() => {
  localStorage.clear()
  vi.useFakeTimers({ shouldAdvanceTime: true })
})
afterEach(() => {
  vi.useRealTimers()
})

const question = (id: string, section: string) => ({
  id, section, level: 'B1', topic: 't', prompt: `Câu ${id}`, options: ['un', 'deux'],
  format: null, audio_url: null, passage: null,
})

it('runs timed sections, moves on when time is up, then shows the estimate', async () => {
  const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime })
  const calls = mockApi({
    'GET /api/exams': () => [{ form: 'A', counts: { listening: 1, structures: 1, reading: 0 }, taken: false, released: false }],
    'POST /api/exams/A/start': () => ({ session_id: 7, form: 'A', sections: [
      { section: 'listening', minutes: 1, question_ids: ['q1'] },
      { section: 'structures', minutes: 1, question_ids: ['q2'] },
      { section: 'reading', minutes: 45, question_ids: [] },
    ] }),
    'GET /api/questions/q1': () => question('q1', 'listening'),
    'GET /api/questions/q2': () => question('q2', 'structures'),
    'POST /api/attempts': () => ({ correct: false, answer: 1, explanation_vi: 'secret', transcript: null,
      grammar_note_id: null, section_rating: 250 }),
    'POST /api/exams/7/finish': () => ({ session_id: 7, form: 'A', sections: [
      { section: 'listening', total: 1, answered: 0, correct: 0, score: 100, se: 300, level: 'A1' },
      { section: 'structures', total: 1, answered: 1, correct: 1, score: 699, se: 300, level: 'C2' },
    ] }),
  })
  renderWithProviders(<Exam />)
  await user.click(await screen.findByRole('button', { name: 'Làm đề A' }))
  await user.click(await screen.findByRole('button', { name: 'Bắt đầu' }))
  expect(await screen.findByText('Câu q1')).toBeInTheDocument()
  expect(screen.getByText('1:00')).toBeInTheDocument()

  await act(async () => { vi.advanceTimersByTime(61_000) })
  expect(await screen.findByText(/Hết giờ/)).toBeInTheDocument()
  await user.click(screen.getByRole('button', { name: 'Bắt đầu' }))
  await user.click(await screen.findByRole('button', { name: /un$/ }))

  expect(await screen.findByText(/Điểm là ước tính/)).toBeInTheDocument()
  expect(screen.getByText(/699 ± 300/)).toBeInTheDocument()
  // The review lists the answered question only (q1 ran out of time).
  expect(screen.getByRole('link', { name: 'Ngữ pháp: t' })).toHaveAttribute('href', '/practice/structures?topic=t')
  expect(screen.getByText(/1 câu sai đã vào Sổ lỗi sai/)).toBeInTheDocument()
  expect(screen.getByRole('heading', { name: 'Xem lại đáp án' })).toBeInTheDocument()
  expect(screen.getAllByText('secret')).toHaveLength(1)
  const attempt = calls.find((c) => c.path === '/api/attempts')
  expect(attempt?.body).toMatchObject({ question_id: 'q2', mode: 'exam', session_id: 7 })
  expect(calls.some((c) => c.path === '/api/exams/7/finish')).toBe(true)
})

it('says when no exam form exists yet', async () => {
  mockApi({ 'GET /api/exams': () => [] })
  renderWithProviders(<Exam />)
  expect(await screen.findByText(/Chưa có đề thi thử/)).toBeInTheDocument()
})

it('resumes an interrupted sitting after remount', async () => {
  const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime })
  mockApi({
    'GET /api/exams': () => [{ form: 'A', counts: { listening: 2, structures: 0, reading: 0 }, taken: false, released: false }],
    'GET /api/exams/active': () => ({
      session_id: 9, form: 'A', day: '2027-01-10', started_at: '2027-01-10T08:00:00Z',
      sections: [{ section: 'listening', minutes: 5, question_ids: ['q1', 'q2'] }],
      answered_ids: ['q1'],
    }),
    'GET /api/questions/q2': () => question('q2', 'listening'),
    'POST /api/attempts': () => ({ correct: true, answer: 0, explanation_vi: 'ok', transcript: null,
      grammar_note_id: null, section_rating: 260 }),
    'POST /api/exams/9/finish': () => ({ session_id: 9, form: 'A', sections: [
      { section: 'listening', total: 2, answered: 2, correct: 2, score: 350, se: 40, level: 'B1' },
    ] }),
  })
  renderWithProviders(<Exam />)
  expect(await screen.findByText(/Bạn đang làm dở/)).toBeInTheDocument()
  await user.click(screen.getByRole('button', { name: 'Tiếp tục làm bài' }))
  await user.click(screen.getByRole('button', { name: 'Bắt đầu' }))
  expect(await screen.findByText('Câu q2')).toBeInTheDocument()
  await user.click(screen.getByRole('button', { name: /un$/ }))
  expect(await screen.findByText(/350 ± 40/)).toBeInTheDocument()
})
