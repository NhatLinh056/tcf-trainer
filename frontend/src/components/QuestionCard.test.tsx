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

it('reports the answer and its explanation to the page in checkpoint mode', async () => {
  const result = {
    correct: false, answer: 1, explanation_vi: 'Sau "il faut que" dùng subjonctif.',
    transcript: null, grammar_note_id: null, section_rating: 240,
  }
  mockApi({ 'GET /api/questions/st-b1-0001': () => question, 'POST /api/attempts': () => result })
  const answered = vi.fn()
  renderWithProviders(
    <QuestionCard questionId="st-b1-0001" mode="checkpoint" onNext={() => {}} onAnswered={answered} />,
  )
  await userEvent.click(await screen.findByRole('button', { name: /viens$/ }))
  await waitFor(() => expect(answered).toHaveBeenCalledTimes(1))
  expect(answered.mock.calls[0][0]).toMatchObject({
    chosen: 0, result, question: { id: 'st-b1-0001', prompt: question.prompt },
  })
})

it('lets the learner replay the audio and read the script after a single-listen answer', async () => {
  mockApi({
    'GET /api/questions/li-b1-0001': () => ({
      ...question, id: 'li-b1-0001', section: 'listening', audio_url: '/audio/x.wav',
    }),
    'POST /api/attempts': () => ({
      correct: true, answer: 1, explanation_vi: 'ok', grammar_note_id: null, section_rating: 300,
      transcript: [{ voice: 'f1', text: 'Bonjour, je suis en retard.' }],
    }),
  })
  vi.spyOn(HTMLMediaElement.prototype, 'play').mockResolvedValue()
  renderWithProviders(<QuestionCard questionId="li-b1-0001" mode="exam" onNext={() => {}} />)
  await userEvent.click(await screen.findByRole('button', { name: 'Nghe' }))
  expect(screen.getByRole('button', { name: /Đang phát|Đã nghe/ })).toBeDisabled()
  await userEvent.click(screen.getByRole('button', { name: /viennes$/ }))
  expect(
    await screen.findByText((_c, el) => el?.tagName === 'SPAN' && el.textContent === 'Bonjour, je suis en retard.')
  ).toBeInTheDocument()
  expect(screen.getByRole('button', { name: /Nghe lại|Đang phát/ })).toBeInTheDocument()
  expect(screen.getByRole('group', { name: 'Tốc độ phát' })).toBeInTheDocument()
})

it('quotes the sentence of the text that gives the answer', async () => {
  mockApi({
    'GET /api/questions/st-b1-0001': () => question,
    'POST /api/attempts': () => ({
      correct: false, answer: 1, explanation_vi: 'Xem câu thứ hai.', transcript: null,
      evidence: 'La bibliothèque est fermée le lundi.', grammar_note_id: null, section_rating: 240,
    }),
  })
  renderWithProviders(<QuestionCard questionId="st-b1-0001" mode="practice" onNext={() => {}} />)
  await userEvent.click(await screen.findByRole('button', { name: /viens$/ }))
  const quote = await screen.findByText('La bibliothèque est fermée le lundi.')
  expect(quote.closest('blockquote')).not.toBeNull()
})

it('credits the source of an adapted reading text', async () => {
  mockApi({
    'GET /api/questions/re-b2-0041-q1': () => ({
      ...question, id: 're-b2-0041-q1', section: 'reading',
      passage: { id: 're-b2-0041', level: 'B2', topic: 'loisirs', format: 'article', title: 'Le carrousel',
        text: 'Le manège ne fonctionne plus.', question_ids: ['re-b2-0041-q1'],
        source: { name: 'Wikinews', url: 'https://fr.wikinews.org/w/index.php?oldid=882248',
          licence: 'CC-BY-SA-4.0', author: 'Contributeurs de Wikinews' } },
    }),
  })
  renderWithProviders(<QuestionCard questionId="re-b2-0041-q1" mode="practice" onNext={() => {}} />)
  expect(await screen.findByRole('link', { name: 'Wikinews' }))
    .toHaveAttribute('href', 'https://fr.wikinews.org/w/index.php?oldid=882248')
  expect(screen.getByText(/Phỏng theo/)).toHaveTextContent(
    'Phỏng theo Wikinews (Contributeurs de Wikinews), CC BY-SA 4.0')
})

it('formats inline grammar notes with NoteText and links to the full lesson', async () => {
  mockApi({
    'GET /api/questions/st-b1-0001': () => question,
    'POST /api/attempts': () => ({
      correct: false, answer: 1, explanation_vi: 'Xem ghi chú.', transcript: null,
      grammar_note_id: 'gn-subjonctif', section_rating: 240,
    }),
    'GET /api/grammar-notes/gn-subjonctif': () => ({
      id: 'gn-subjonctif', level: 'B1', title: 'Le subjonctif',
      body_md: '• Cấu trúc: que + subjonctif.', category: 'grammar',
      examples: [], pitfalls_vi: null, quick_check_ids: [],
    }),
  })
  renderWithProviders(<QuestionCard questionId="st-b1-0001" mode="practice" onNext={() => {}} />)
  await userEvent.click(await screen.findByRole('button', { name: /viens$/ }))
  await userEvent.click(await screen.findByRole('button', { name: 'Xem ghi chú ngữ pháp' }))
  expect(await screen.findByText('Cấu trúc')).toBeInTheDocument()
  expect(screen.getByRole('link', { name: /Mở bài học đầy đủ/ }))
    .toHaveAttribute('href', '/knowledge/gn-subjonctif')
})

it('supports keyboard shortcuts 1-4, Enter, R, and clickable words in transcript', async () => {
  const next = vi.fn()
  mockApi({
    'GET /api/questions/li-b1-0002': () => ({
      ...question, id: 'li-b1-0002', section: 'listening', audio_url: '/audio/x.wav',
    }),
    'POST /api/attempts': () => ({
      correct: true, answer: 1, explanation_vi: 'Đúng.', grammar_note_id: null, section_rating: 300,
      transcript: [{ voice: 'f1', text: 'Bonjour.' }],
    }),
    'GET /api/vocab/lookup': () => [{
      id: 'vo-1', fr: 'bonjour', vi: 'xin chào', pos: 'other', gender: null,
      level: 'A1', theme: 'quotidien', example_fr: null, example_vi: null,
      source: 'content', audio_url: null, human_audio: null, ipa: 'bɔ̃ʒuʁ',
    }],
  })
  const playSpy = vi.spyOn(HTMLMediaElement.prototype, 'play').mockResolvedValue()
  renderWithProviders(<QuestionCard questionId="li-b1-0002" mode="practice" onNext={next} />)
  await screen.findByText(question.prompt)

  await userEvent.keyboard('r')
  expect(playSpy).toHaveBeenCalled()
  await userEvent.keyboard('2')
  expect(await screen.findByText('Đúng rồi')).toBeInTheDocument()

  await userEvent.click(screen.getByRole('button', { name: 'Bonjour' }))
  expect(await screen.findByText(/xin chào/)).toBeInTheDocument()

  await userEvent.keyboard('{Escape}')
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument()

  // Clear focus off buttons so Enter triggers the global shortcut.
  ;(document.activeElement as HTMLElement | null)?.blur()
  await userEvent.keyboard('{Enter}')
  expect(next).toHaveBeenCalledTimes(1)
})

it('bookmarks a question, saves a personal note, and removes the bookmark', async () => {
  const calls = mockApi({
    'GET /api/questions/st-b1-0001': () => ({ ...question, bookmarked: false, bookmark_note: null }),
    'PUT /api/questions/st-b1-0001/bookmark': () => ({ status: 'bookmarked', note: 'Nhớ subjonctif' }),
    'DELETE /api/questions/st-b1-0001/bookmark': () => null,
  })
  renderWithProviders(<QuestionCard questionId="st-b1-0001" mode="practice" onNext={() => {}} />)
  await screen.findByText(question.prompt)

  await userEvent.click(screen.getByRole('button', { name: '☆ Lưu câu' }))
  expect(await screen.findByRole('button', { name: '★ Đã lưu' })).toBeInTheDocument()

  await userEvent.click(screen.getByRole('button', { name: 'Ghi chú' }))
  await userEvent.type(screen.getByLabelText('Ghi chú cá nhân'), 'Nhớ subjonctif')
  await userEvent.click(screen.getByRole('button', { name: 'Lưu ghi chú' }))
  await waitFor(() => {
    const puts = calls.filter((c) => c.method === 'PUT' && c.path.endsWith('/bookmark'))
    expect(puts.length).toBe(2)
    expect(puts[1].body).toMatchObject({ note: 'Nhớ subjonctif' })
  })

  await userEvent.click(screen.getByRole('button', { name: '★ Đã lưu' }))
  expect(await screen.findByRole('button', { name: '☆ Lưu câu' })).toBeInTheDocument()
  expect(calls.some((c) => c.method === 'DELETE' && c.path.endsWith('/bookmark'))).toBe(true)
})
