import { screen } from '@testing-library/react'
import { expect, it } from 'vitest'
import { mockApi, renderWithProviders } from '../test/utils'
import Progress from './Progress'

it('distinguishes missing data from zero accuracy', async () => {
  mockApi({ 'GET /api/stats/progress': () => ({
    target_level: 'B1', target_score: 300, weeks: [], topics: [], exams: [],
  }) })
  renderWithProviders(<Progress />)
  expect(await screen.findByText(/Chưa có lượt luyện tập/)).toBeInTheDocument()
  expect(screen.getByText(/Chưa có kết quả thi thử/)).toBeInTheDocument()
})

it('shows weak topics and the estimated gap to the target', async () => {
  mockApi({ 'GET /api/stats/progress': () => ({
    target_level: 'B1', target_score: 300,
    weeks: [{ start: '2027-01-04', end: '2027-01-10', total: 4, correct: 1 }],
    topics: [{ section: 'listening', topic: 'travail', total: 4, correct: 1 }],
    exams: [{ form: 'A', day: '2027-01-10', sections: [
      { section: 'listening', score: 271, se: 33, level: 'A2' },
    ] }],
  }) })
  renderWithProviders(<Progress />)
  expect(await screen.findByText(/Công việc/)).toBeInTheDocument()
  expect(screen.getByText(/Còn 29 điểm/)).toBeInTheDocument()
  expect(screen.getAllByText(/25%/).length).toBeGreaterThan(0)
})

it('shows section, dictation, vocab and external listening summaries when provided', async () => {
  mockApi({ 'GET /api/stats/progress': () => ({
    target_level: 'B1', target_score: 300, weeks: [], topics: [], exams: [],
    sections: [{ section: 'listening', rating: 280, level: 'A2', correct_28d: 6, total_28d: 10 }],
    dictation: { sentences_28d: 12, avg_accuracy_28d: 0.85 },
    vocab: { total: 100, learned: 40, known: 15, reviews_28d: 90 },
    external_listening_minutes_28d: 45,
  }) })
  renderWithProviders(<Progress />)
  expect(await screen.findByText(/12 câu/)).toBeInTheDocument()
  expect(screen.getByText(/15\/100 chắc/)).toBeInTheDocument()
  expect(screen.getByText(/45 phút/)).toBeInTheDocument()
  expect(screen.getByText(/6\/10 · 60%/)).toBeInTheDocument()
})

it('renders Elo trend chart and readiness forecast when provided', async () => {
  mockApi({ 'GET /api/stats/progress': () => ({
    target_level: 'B1', target_score: 300, weeks: [], topics: [], exams: [],
    elo_history: [
      { day: '2027-01-01', section: 'listening', rating: 250 },
      { day: '2027-01-10', section: 'listening', rating: 280 },
      { day: '2027-01-01', section: 'reading', rating: 260 },
      { day: '2027-01-10', section: 'reading', rating: 295 },
    ],
    readiness: {
      status: 'on_track', weakest_section: 'listening', min_rating: 280,
      target_score: 300, gap: 20, days_left: 60, velocity_per_week: 10,
      estimated_weeks: 2, summary_vi: 'Theo đà +10 điểm/tuần, dự kiến đạt sau khoảng 2 tuần.',
    },
  }) })
  renderWithProviders(<Progress />)
  expect(await screen.findByText(/Dự báo sẵn sàng thi/)).toBeInTheDocument()
  expect(screen.getByText(/dự kiến đạt sau khoảng 2 tuần/)).toBeInTheDocument()
  expect(screen.getByRole('group', { name: /Xu hướng điểm Elo/ })).toBeInTheDocument()

  const { default: userEvent } = await import('@testing-library/user-event')
  const toggleListening = screen.getByRole('button', { name: 'Nghe' })
  expect(toggleListening).toHaveAttribute('aria-pressed', 'true')
  await userEvent.click(toggleListening)
  expect(toggleListening).toHaveAttribute('aria-pressed', 'false')
})

it('loads and displays review details for a finished exam sitting', async () => {
  const { default: userEvent } = await import('@testing-library/user-event')
  mockApi({
    'GET /api/stats/progress': () => ({
      target_level: 'B1', target_score: 300, weeks: [], topics: [],
      exams: [{ session_id: 42, form: 'A', day: '2027-01-10', sections: [
        { section: 'structures', score: 310, se: 25, level: 'B1' },
      ] }],
    }),
    'GET /api/exams/42/review': () => [{
      question: {
        id: 'ex-1', section: 'structures', level: 'B1', topic: 't',
        prompt: 'Je ___ content.', options: ['suis', 'es'], format: null,
        audio_url: null, passage: null,
      },
      chosen: 1,
      result: {
        correct: false, answer: 0, explanation_vi: 'Với je dùng suis.',
        transcript: null, evidence: null, grammar_note_id: null, section_rating: 0,
      },
    }],
  })
  renderWithProviders(<Progress />)
  await userEvent.click(await screen.findByRole('button', { name: 'Xem lại bài làm' }))
  expect(await screen.findByText('Je ___ content.')).toBeInTheDocument()
  expect(screen.getByText('Với je dùng suis.')).toBeInTheDocument()
})
