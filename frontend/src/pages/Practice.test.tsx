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
  expect(screen.queryByText(/Chọn từ hoặc cấu trúc đúng/)).not.toBeInTheDocument()
  expect(screen.getByText('Câu 2 / 3')).toBeInTheDocument()
  await userEvent.click(screen.getByRole('button', { name: /suis$/ }))
  await userEvent.click(await screen.findByRole('button', { name: 'Câu tiếp' }))
  expect(await screen.findByText('Il ___ ici.')).toBeInTheDocument()
  expect(screen.getByText('Câu 3 / 3')).toBeInTheDocument()
  await userEvent.click(screen.getByRole('button', { name: /est$/ }))
  await userEvent.click(await screen.findByRole('button', { name: 'Câu tiếp' }))
  expect(screen.getByText(/Xong phần ngữ pháp/)).toBeInTheDocument()
})

it('filters listening practice by selected format chip', async () => {
  const calls = mockApi({
    'GET /api/today': () => ({
      day: '2027-01-10', streak: 0, days_left: null, thin_sections: [],
      tasks: [{ kind: 'listening', title_vi: 'Nghe', planned: 1, done: 0, item_ids: ['q1'] }],
    }),
    'GET /api/practice/filters': () => ({
      levels: [{ value: 'B1', count: 10 }, { value: 'B2', count: 6 }],
      formats: [{ value: 'dialogue', count: 12 }, { value: 'announcement', count: 4 }],
      topics: [{ value: 'travail', count: 8 }],
      unseen_count: 14,
      mistake_count: 2,
      bookmarked_count: 1,
    }),
    'GET /api/practice/next': () => ({ item_ids: ['q-ann'] }),
    'GET /api/questions/q1': () => ({
      id: 'q1', section: 'listening', level: 'B1', topic: 't', prompt: 'Câu gốc',
      options: ['a', 'b'], format: 'dialogue', audio_url: null, passage: null,
    }),
    'GET /api/questions/q-ann': () => ({
      id: 'q-ann', section: 'listening', level: 'B1', topic: 't', prompt: 'Thông báo sân bay',
      options: ['a', 'b'], format: 'announcement', audio_url: null, passage: null,
    }),
  })
  renderWithProviders(
    <Routes><Route path="/practice/:section" element={<Practice />} /></Routes>, '/practice/listening',
  )
  expect(await screen.findByText('Câu gốc')).toBeInTheDocument()
  expect(screen.queryByRole('button', { name: 'Thông báo (4)' })).not.toBeInTheDocument()
  await userEvent.click(screen.getByRole('button', { name: 'Lọc' }))
  await userEvent.click(await screen.findByRole('button', { name: 'Thông báo (4)' }))
  expect(await screen.findByText('Thông báo sân bay')).toBeInTheDocument()
  expect(screen.queryByRole('button', { name: 'Hội thoại (12)' })).not.toBeInTheDocument()
  await userEvent.click(screen.getByRole('button', { name: 'Về bài hôm nay' }))
  expect(await screen.findByText('Câu gốc')).toBeInTheDocument()
  expect(calls.some((c) => c.path === '/api/practice/next')).toBe(true)
})

it('applies combined custom practice filters (level + status)', async () => {
  const nextUrls: string[] = []
  mockApi({
    'GET /api/today': () => ({
      day: '2027-01-10', streak: 0, days_left: null, thin_sections: [],
      tasks: [{ kind: 'structures', title_vi: 'Ngữ pháp', planned: 1, done: 0, item_ids: ['q1'] }],
    }),
    'GET /api/practice/filters': () => ({
      levels: [{ value: 'B1', count: 10 }, { value: 'B2', count: 5 }],
      formats: [],
      topics: [{ value: 'travail', count: 4 }],
      unseen_count: 12,
      mistake_count: 2,
      bookmarked_count: 3,
    }),
    'GET /api/practice/next': (url) => {
      nextUrls.push(url.search)
      return { item_ids: ['q-bm'] }
    },
    'GET /api/questions/q1': () => ({
      id: 'q1', section: 'structures', level: 'B1', topic: 'travail', prompt: 'Câu ngữ pháp gốc',
      options: ['a', 'b'], format: null, audio_url: null, passage: null,
    }),
    'GET /api/questions/q-bm': () => ({
      id: 'q-bm', section: 'structures', level: 'B2', topic: 'travail', prompt: 'Câu B2 đã lưu',
      options: ['a', 'b'], format: null, audio_url: null, passage: null,
    }),
  })
  renderWithProviders(
    <Routes><Route path="/practice/:section" element={<Practice />} /></Routes>, '/practice/structures',
  )
  expect(await screen.findByText('Câu ngữ pháp gốc')).toBeInTheDocument()
  await userEvent.click(screen.getByRole('button', { name: 'Lọc' }))
  await userEvent.selectOptions(await screen.findByLabelText('Lọc cấp độ'), 'B2')
  await userEvent.selectOptions(screen.getByLabelText('Lọc trạng thái'), 'bookmarked')
  await userEvent.click(screen.getByRole('button', { name: 'Áp dụng lọc' }))
  expect(await screen.findByText('Câu B2 đã lưu')).toBeInTheDocument()
  expect(nextUrls[0]).toContain('level=B2')
  expect(nextUrls[0]).toContain('status=bookmarked')
})

it('shows session score recap and lets the learner retry missed questions', async () => {
  let clock = 10_000_000
  vi.spyOn(Date, 'now').mockImplementation(() => (clock += 1000))
  mockApi({
    'GET /api/today': () => ({
      day: '2027-01-10', streak: 0, days_left: null, thin_sections: [],
      tasks: [{ kind: 'structures', title_vi: 'Ngữ pháp', planned: 2, done: 0, item_ids: ['q1', 'q2'] }],
    }),
    'GET /api/practice/filters': () => ({
      levels: [], formats: [], topics: [], unseen_count: 2, mistake_count: 0, bookmarked_count: 0,
    }),
    'GET /api/questions/q1': () => ({
      id: 'q1', section: 'structures', level: 'B1', topic: 't', prompt: 'Câu một',
      options: ['a', 'b', 'c', 'd'], format: null, audio_url: null, passage: null,
    }),
    'GET /api/questions/q2': () => ({
      id: 'q2', section: 'structures', level: 'B1', topic: 't', prompt: 'Câu hai',
      options: ['a', 'b', 'c', 'd'], format: null, audio_url: null, passage: null,
    }),
    'POST /api/attempts': (_u, { body }) => {
      const qid = (body as { question_id: string }).question_id
      return {
        correct: qid === 'q1', answer: 0, explanation_vi: 'Giải thích.',
        transcript: null, grammar_note_id: null, section_rating: 300,
      }
    },
  })
  renderWithProviders(
    <Routes><Route path="/practice/:section" element={<Practice />} /></Routes>, '/practice/structures',
  )
  expect(await screen.findByText(/Chọn từ hoặc cấu trúc đúng/)).toBeInTheDocument()
  await userEvent.click(await screen.findByRole('button', { name: /a$/ }))
  await userEvent.click(await screen.findByRole('button', { name: 'Câu tiếp' }))
  expect(await screen.findByText('Đúng 1/1')).toBeInTheDocument()
  expect(screen.queryByText(/Chọn từ hoặc cấu trúc đúng/)).not.toBeInTheDocument()
  await userEvent.click(await screen.findByRole('button', { name: /a$/ }))
  await userEvent.click(await screen.findByRole('button', { name: 'Câu tiếp' }))
  expect(await screen.findByText('1/2 câu đúng (50%)')).toBeInTheDocument()
  await userEvent.click(screen.getByRole('button', { name: 'Làm lại 1 câu vừa sai' }))
  expect(await screen.findByText('Câu hai')).toBeInTheDocument()
})

it('opens the exact topic and level that a link names', async () => {
  const urls: string[] = []
  mockApi({
    'GET /api/today': () => ({ day: '2027-01-10', streak: 0, days_left: null, thin_sections: [], tasks: [] }),
    'GET /api/practice/next': (url) => { urls.push(url.search); return { item_ids: ['q9'] } },
    'GET /api/questions/q9': () => ({
      id: 'q9', section: 'reading', level: 'B1', topic: 'logement', options: ['a', 'b', 'c', 'd'],
      format: null, audio_url: null, passage: null, prompt: 'Combien coûte le loyer ?',
    }),
  })
  renderWithProviders(
    <Routes><Route path="/practice/:section" element={<Practice />} /></Routes>,
    '/practice/reading?topic=logement&level=B1',
  )
  expect(await screen.findByText('Combien coûte le loyer ?')).toBeInTheDocument()
  expect(urls).toEqual([expect.stringContaining('level=B1&topic=logement')])
  expect(screen.getByRole('list', { name: 'Phiếu trả lời' })).toBeInTheDocument()
})
