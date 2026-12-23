import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { expect, it } from 'vitest'
import { mockApi, renderWithProviders } from '../test/utils'
import ReviewList, { type Reviewed } from './ReviewList'

const items: Reviewed[] = [
  {
    question: {
      id: 'q1', section: 'structures', level: 'B1', topic: 't',
      prompt: 'Câu đúng', options: ['a', 'b'], format: null, audio_url: null, passage: null,
      bookmarked: false,
    },
    chosen: 0,
    result: {
      correct: true, answer: 0, explanation_vi: 'Giải thích 1',
      transcript: null, evidence: null, grammar_note_id: null, section_rating: 0,
    },
  },
  {
    question: {
      id: 'q2', section: 'structures', level: 'B1', topic: 't',
      prompt: 'Câu sai', options: ['c', 'd'], format: null, audio_url: null, passage: null,
      bookmarked: false,
    },
    chosen: 1,
    result: {
      correct: false, answer: 0, explanation_vi: 'Giải thích 2',
      transcript: null, evidence: null, grammar_note_id: null, section_rating: 0,
    },
  },
]

it('filters wrong answers and bookmarks a reviewed question', async () => {
  const calls = mockApi({
    'PUT /api/questions/q2/bookmark': () => ({
      question_id: 'q2', note: '', day: '2027-01-10',
    }),
  })
  renderWithProviders(<ReviewList items={items} />)
  expect(screen.getByText('Câu đúng')).toBeInTheDocument()
  expect(screen.getByText('Câu sai')).toBeInTheDocument()

  await userEvent.click(screen.getByRole('button', { name: 'Chỉ câu sai (1)' }))
  expect(screen.queryByText('Câu đúng')).not.toBeInTheDocument()
  expect(screen.getByText('Câu sai')).toBeInTheDocument()

  await userEvent.click(screen.getByRole('button', { name: 'Lưu câu' }))
  expect(await screen.findByRole('button', { name: 'Đã lưu' })).toBeInTheDocument()
  expect(calls.find((c) => c.path === '/api/questions/q2/bookmark')?.method).toBe('PUT')
})
