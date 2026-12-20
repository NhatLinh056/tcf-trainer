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
