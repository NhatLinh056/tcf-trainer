import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route, Routes } from 'react-router-dom'
import { expect, it, vi } from 'vitest'
import { mockApi, renderWithProviders } from '../test/utils'
import Practice from './Practice'

it('resumes at the first unanswered question and skips the one answered in a lesson', async () => {
  let clock = Date.now()
  vi.spyOn(Date, 'now').mockImplementation(() => (clock += 1000))
  const question = {
    section: 'structures', level: 'B1', topic: 'temps', options: ['suis', 'es', 'est', 'sont'],
    format: null, audio_url: null, passage: null,
  }
  const remaining = ['q1', 'q3']
  mockApi({
    'GET /api/today': () => ({
      day: '2027-01-10', streak: 0, days_left: null, thin_sections: [],
      tasks: [{ kind: 'structures', title_vi: 'Ngữ pháp', planned: 3, done: 3 - remaining.length,
        item_ids: ['q1', 'q2', 'q3'], remaining_ids: remaining }],
    }),
    'GET /api/questions/q1': () => ({ ...question, id: 'q1', prompt: 'Je ___ ici.' }),
    'GET /api/questions/q2': () => ({ ...question, id: 'q2', prompt: 'Tu ___ ici.' }),
    'GET /api/questions/q3': () => ({ ...question, id: 'q3', prompt: 'Il ___ ici.' }),
    'POST /api/attempts': () => {
      remaining.shift()
      return { correct: true, answer: remaining.length ? 0 : 2, explanation_vi: 'Đúng.',
        transcript: null, grammar_note_id: null, section_rating: 260 }
    },
  })
  renderWithProviders(
    <Routes><Route path="/practice/:section" element={<Practice />} /></Routes>, '/practice/structures',
  )
  expect(await screen.findByText('Je ___ ici.')).toBeInTheDocument()
  expect(screen.getByText('Câu 2 / 3')).toBeInTheDocument()
  await userEvent.click(screen.getByRole('button', { name: /suis$/ }))
  await userEvent.click(await screen.findByRole('button', { name: 'Câu tiếp' }))
  expect(await screen.findByText('Il ___ ici.')).toBeInTheDocument()
  expect(screen.getByText('Câu 3 / 3')).toBeInTheDocument()
  await userEvent.click(screen.getByRole('button', { name: /est$/ }))
  await userEvent.click(await screen.findByRole('button', { name: 'Câu tiếp' }))
  expect(screen.getByText(/Xong phần ngữ pháp/)).toBeInTheDocument()
})
