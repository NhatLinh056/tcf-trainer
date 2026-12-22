import { fireEvent, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { expect, it } from 'vitest'
import { mockApi, renderWithProviders } from '../test/utils'
import Dictation from './Dictation'

const listing = [{ id: 'di-a2-0001', title: 'Au marché', level: 'A2', topic: 'q', sentence_count: 1 }]
const detail = { id: 'di-a2-0001', title: 'Au marché', level: 'A2', topic: 'q', sentence_count: 1,
  audio_urls: ['/audio/a.wav'] }
const CHECK = 'POST /api/dictations/di-a2-0001/sentences/0/check'

function partial() {
  return { perfect: false, score: null, expected: null, added_entry_ids: [], marks: [
    { typed: 'le', status: 'correct' }, { typed: 'loyé', status: 'wrong' },
    { typed: null, status: 'missing' }] }
}

function done(typed: string) {
  return {
    perfect: true, expected: 'Le loyer cher.', added_entry_ids: ['vo-1'],
    marks: [{ typed, status: 'correct' }],
    score: { accuracy: 1, tokens: [{ expected: 'Le', typed: 'le', status: 'correct' }] },
  }
}

async function open() {
  renderWithProviders(<Dictation />)
  await userEvent.click(await screen.findByRole('button', { name: /Au marché/ }))
  return screen.findByLabelText('Câu bạn nghe được')
}

it('marks words without revealing them, keeps the box editable, then finishes', async () => {
  let n = 0
  const calls = mockApi({
    'GET /api/dictations': () => listing,
    'GET /api/dictations/di-a2-0001': () => detail,
    'GET /api/today': () => ({ tasks: [] }),
    [CHECK]: () => (++n === 1 ? partial() : done('le')),
  })
  const box = await open()
  await userEvent.type(box, 'le loyé{Enter}')
  const marks = await screen.findByLabelText('Từ đúng và sai')
  expect(marks).toHaveTextContent('le')
  expect(marks).toHaveTextContent('loyé')
  expect(screen.queryByText(/loyer/)).not.toBeInTheDocument()
  expect(box).not.toHaveAttribute('readonly')

  await userEvent.clear(box)
  await userEvent.type(box, 'le loyer cher{Enter}')
  expect(
    await screen.findByText((_c, el) => el?.className === 'fr answer' && el.textContent === 'Le loyer cher.')
  ).toBeInTheDocument()
  expect(screen.getByText(/Đã thêm 1 từ/)).toBeInTheDocument()
  const checks = calls.filter((c) => c.method === 'POST')
  expect(checks.map((c) => (c.body as { reveal: boolean }).reveal)).toEqual([false, false])
})

it('reveals the answer on request', async () => {
  const calls = mockApi({
    'GET /api/dictations': () => listing,
    'GET /api/dictations/di-a2-0001': () => detail,
    'GET /api/today': () => ({ tasks: [] }),
    [CHECK]: (_u, { body }) => ((body as { reveal: boolean }).reveal
      ? { ...done('le'), perfect: false, score: { accuracy: 0.5, tokens: [] } } : partial()),
  })
  const box = await open()
  await userEvent.type(box, 'le loyé{Enter}')
  await userEvent.click(await screen.findByRole('button', { name: 'Xem đáp án' }))
  expect(
    await screen.findByText((_c, el) => el?.className === 'fr answer' && el.textContent === 'Le loyer cher.')
  ).toBeInTheDocument()
  expect(screen.getByText('Lần kiểm tra đầu đúng 50%')).toBeInTheDocument()
  expect(calls.filter((c) => c.method === 'POST').at(-1)?.body).toMatchObject({ reveal: true })
})

it('fetches a first-letter hint after a failed check', async () => {
  mockApi({
    'GET /api/dictations': () => listing,
    'GET /api/dictations/di-a2-0001': () => detail,
    'GET /api/today': () => ({ tasks: [] }),
    [CHECK]: () => partial(),
    'GET /api/dictations/di-a2-0001/sentences/0/hint': () => ({ hint: 'L_ l____ c___.' }),
  })
  const box = await open()
  await userEvent.type(box, 'le{Enter}')
  await userEvent.click(await screen.findByRole('button', { name: 'Gợi ý chữ đầu' }))
  expect(await screen.findByLabelText('Gợi ý')).toHaveTextContent('L_ l____ c___.')
})

it('replays the audio on a lone Ctrl tap', async () => {
  mockApi({
    'GET /api/dictations': () => listing,
    'GET /api/dictations/di-a2-0001': () => detail,
    'GET /api/today': () => ({ tasks: [] }),
  })
  const plays: number[] = []
  HTMLMediaElement.prototype.play = function () { plays.push(1); return Promise.resolve() }
  const box = await open()
  fireEvent.keyDown(box, { key: 'Control' })
  fireEvent.keyUp(box, { key: 'Control' })
  await waitFor(() => expect(plays.length).toBe(1))
  fireEvent.keyDown(box, { key: 'Control' })
  fireEvent.keyDown(box, { key: 'v', ctrlKey: true })
  fireEvent.keyUp(box, { key: 'Control' })
  expect(plays.length).toBe(1)
})

it('after corrections, shows the first-check score instead of "Chính xác"', async () => {
  let n = 0
  mockApi({
    'GET /api/dictations': () => listing,
    'GET /api/dictations/di-a2-0001': () => detail,
    'GET /api/today': () => ({ tasks: [] }),
    [CHECK]: () => (++n === 1 ? partial() : {
      ...done('le'),
      score: { accuracy: 0.5, tokens: [{ expected: 'Le', typed: 'le', status: 'correct' },
        { expected: 'loyer', typed: 'loyé', status: 'wrong' }] },
    }),
  })
  const box = await open()
  await userEvent.type(box, 'le loyé{Enter}')
  await screen.findByLabelText('Từ đúng và sai')
  await userEvent.clear(box)
  await userEvent.type(box, 'le loyer cher{Enter}')
  expect(await screen.findByText('Đã sửa đúng. Lần kiểm tra đầu đúng 50%')).toBeInTheDocument()
  expect(screen.queryByText('Chính xác')).not.toBeInTheDocument()
  expect(screen.getByLabelText('Kết quả từng từ')).toHaveTextContent('loyé')
})

it('names the real speakers of the recordings', async () => {
  mockApi({
    'GET /api/dictations': () => listing,
    'GET /api/dictations/di-a2-0001': () => ({ ...detail, speakers: [{ author: 'Rx', licence: 'CC-BY-4.0' }] }),
  })
  await open()
  expect(screen.getByText(/Giọng đọc/)).toHaveTextContent('Giọng đọc: Rx, Tatoeba (CC BY 4.0)')
})

it('filters dictations by level chips', async () => {
  mockApi({
    'GET /api/dictations': () => [
      { id: 'di-a2-1', title: 'Au marché', level: 'A2', topic: 'q', sentence_count: 1 },
      { id: 'di-b2-1', title: 'La réunion', level: 'B2', topic: 'q', sentence_count: 1 },
    ],
    'GET /api/today': () => ({ tasks: [] }),
  })
  renderWithProviders(<Dictation />)
  expect(await screen.findByRole('button', { name: /Au marché/ })).toBeInTheDocument()
  expect(screen.getByRole('button', { name: /La réunion/ })).toBeInTheDocument()
  await userEvent.click(screen.getByRole('button', { name: 'B2' }))
  expect(screen.getByRole('button', { name: /La réunion/ })).toBeInTheDocument()
  expect(screen.queryByRole('button', { name: /Au marché/ })).not.toBeInTheDocument()
})

it('runs listening cloze mode with per-blank feedback, first-letter hints, and completion', async () => {
  let checks = 0
  mockApi({
    'GET /api/dictations': () => listing,
    'GET /api/dictations/di-a2-0001': () => detail,
    'GET /api/today': () => ({ tasks: [] }),
    'GET /api/dictations/di-a2-0001/sentences/0/cloze': (url) => ({
      blank_count: 2,
      parts: [
        { kind: 'text', text: 'Il part ' },
        { kind: 'blank', index: 0, length: 6, first_letter: url.searchParams.get('hint') === 'true' ? 'd' : null },
        { kind: 'text', text: ' en ' },
        { kind: 'blank', index: 1, length: 5, first_letter: url.searchParams.get('hint') === 'true' ? 't' : null },
        { kind: 'text', text: '.' },
      ],
    }),
    'POST /api/dictations/di-a2-0001/sentences/0/cloze/check': () => (++checks === 1
      ? {
        perfect: false,
        accuracy: null,
        expected: null,
        added_entry_ids: [],
        results: [
          { index: 0, typed: 'demin', correct: false, expected: null },
          { index: 1, typed: 'train', correct: true, expected: null },
        ],
      }
      : {
        perfect: true,
        accuracy: 0.5,
        expected: 'Il part demain en train.',
        added_entry_ids: ['vo-demain'],
        results: [
          { index: 0, typed: 'demain', correct: true, expected: 'demain' },
          { index: 1, typed: 'train', correct: true, expected: 'train' },
        ],
      }),
  })
  renderWithProviders(<Dictation />)
  await userEvent.click(await screen.findByRole('button', { name: 'Nghe điền khuyết' }))
  await userEvent.click(await screen.findByRole('button', { name: /Au marché/ }))
  const b1 = await screen.findByLabelText('Chỗ trống 1')
  const b2 = screen.getByLabelText('Chỗ trống 2')
  await userEvent.type(b1, 'demin')
  await userEvent.type(b2, 'train')
  await userEvent.click(screen.getByRole('button', { name: 'Kiểm tra' }))
  await waitFor(() => expect(b1).toHaveClass('bad'))
  expect(b2).toHaveClass('ok')
  expect(screen.queryByText(/demain/)).not.toBeInTheDocument()

  await userEvent.click(screen.getByRole('button', { name: 'Gợi ý chữ đầu' }))
  await waitFor(() => expect(screen.getByLabelText('Chỗ trống 1')).toHaveAttribute('placeholder', 'd…'))

  await userEvent.clear(b1)
  await userEvent.type(b1, 'demain')
  await userEvent.click(screen.getByRole('button', { name: 'Kiểm tra' }))
  expect(await screen.findByText('Đã sửa đúng. Lần kiểm tra đầu đúng 50%')).toBeInTheDocument()
  expect(screen.getByText(/Đã thêm 1 từ/)).toBeInTheDocument()
})
