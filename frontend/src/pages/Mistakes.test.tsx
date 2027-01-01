import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { expect, it } from 'vitest'
import { mockApi, renderWithProviders } from '../test/utils'
import Mistakes from './Mistakes'

it('lists mistakes, filters by section, and starts retry drill', async () => {
  mockApi({
    'GET /api/practice/mistakes': (url) => {
      const sec = url.searchParams.get('section')
      const rows = [
        {
          question_id: 'st-1', section: 'structures', level: 'B1', topic: 'temps',
          format: null, prompt: 'Il faut que tu ___ ici.', wrong_count: 2,
          last_day: '2027-01-09', stage: 0, due_day: '2020-01-11', grammar_note_id: 'gn-subj', grammar_note_title: 'Subjonctif',
        },
        {
          question_id: 'li-1', section: 'listening', level: 'A2', topic: 'voyage',
          format: 'announcement', prompt: 'Où va le train ?', wrong_count: 1,
          last_day: '2027-01-08', stage: 1, due_day: '2999-01-15', grammar_note_id: null, grammar_note_title: null,
        },
      ]
      return sec ? rows.filter((r) => r.section === sec) : rows
    },
    'GET /api/questions/st-1': () => ({
      id: 'st-1', section: 'structures', level: 'B1', topic: 'temps',
      prompt: 'Il faut que tu ___ ici.', options: ['viens', 'viennes', 'venir', 'venu'],
      format: null, audio_url: null, passage: null,
    }),
  })
  renderWithProviders(<Mistakes />, '/mistakes')
  expect(await screen.findByText('Il faut que tu ___ ici.')).toBeInTheDocument()
  expect(screen.getByText('Où va le train ?')).toBeInTheDocument()

  await userEvent.click(screen.getByRole('tab', { name: 'Ngữ pháp' }))
  expect(await screen.findByText('Il faut que tu ___ ici.')).toBeInTheDocument()
  expect(screen.queryByText('Où va le train ?')).not.toBeInTheDocument()

  await userEvent.click(screen.getByRole('button', { name: 'Ôn 1 câu đến hạn' }))
  expect(await screen.findByText('Câu 1 / 1')).toBeInTheDocument()
})

it('says when each mistake comes back', async () => {
  mockApi({
    'GET /api/practice/mistakes': () => [
      { question_id: 'a', section: 'structures', level: 'B1', topic: 'temps', format: null, prompt: 'Un ___.', wrong_count: 1,
        last_day: '2027-01-09', stage: 1, due_day: '2999-01-15', grammar_note_id: null, grammar_note_title: null },
    ],
  })
  renderWithProviders(<Mistakes />, '/mistakes')
  expect(await screen.findByText(/Ôn lại ngày 15\/01, cần đúng thêm 1 lần/)).toBeInTheDocument()
  expect(screen.getByRole('button', { name: 'Ôn trước 1 câu' })).toBeInTheDocument()
})

it('opens the share of today straight from the daily plan', async () => {
  mockApi({
    'GET /api/practice/mistakes': () => [],
    'GET /api/today': () => ({ day: '2027-01-10', days_left: null, streak: 0, thin_sections: [], tasks: [
      { kind: 'mistakes', title_vi: 'Ôn lại câu sai', planned: 3, done: 1, item_ids: ['x', 'a', 'b'], remaining_ids: ['a', 'b'] }] }),
    'GET /api/questions/a': () => ({ id: 'a', section: 'structures', level: 'B1', topic: 'temps',
      prompt: 'Premier ___.', options: ['un', 'deux', 'trois', 'quatre'], format: null, audio_url: null, passage: null }),
  })
  renderWithProviders(<Mistakes />, '/mistakes?today=1')
  expect(await screen.findByText('Câu 1 / 2')).toBeInTheDocument()
  expect(await screen.findByText('Premier ___.')).toBeInTheDocument()
})

it('filters mistakes with quick search input', async () => {
  mockApi({
    'GET /api/practice/mistakes': () => [
      {
        question_id: 'st-1', section: 'structures', level: 'B1', topic: 'temps',
        format: null, prompt: 'Il faut que tu ___ ici.', wrong_count: 2,
        last_day: '2027-01-09', stage: 0, due_day: '2020-01-11', grammar_note_id: 'gn-subj', grammar_note_title: 'Subjonctif',
      },
      {
        question_id: 'li-1', section: 'listening', level: 'A2', topic: 'voyage',
        format: 'announcement', prompt: 'Où va le train ?', wrong_count: 1,
        last_day: '2027-01-08', stage: 1, due_day: '2999-01-15', grammar_note_id: null, grammar_note_title: null,
      },
    ],
  })
  renderWithProviders(<Mistakes />, '/mistakes')
  expect(await screen.findByText('Il faut que tu ___ ici.')).toBeInTheDocument()
  await userEvent.type(screen.getByLabelText('Tìm trong sổ lỗi sai'), 'train')
  expect(screen.getByText('Où va le train ?')).toBeInTheDocument()
  expect(screen.queryByText('Il faut que tu ___ ici.')).not.toBeInTheDocument()
})

it('asks for every mistake instead of silently stopping at 50', async () => {
  let limit = 0
  mockApi({
    'GET /api/practice/mistakes': (url) => {
      limit = Number(url.searchParams.get('limit'))
      return Array.from({ length: Math.min(limit, 130) }, (_, i) => ({
        question_id: `st-${i}`, section: 'structures', level: 'B1', topic: 'temps', format: null,
        prompt: `Phrase ${i}`, wrong_count: 1, last_day: '2027-01-09', stage: 0, due_day: '2020-01-11', grammar_note_id: null, grammar_note_title: null,
      }))
    },
  })
  renderWithProviders(<Mistakes />, '/mistakes')
  expect(await screen.findByText('130 câu đến hạn, 0 câu chờ ôn lại.')).toBeInTheDocument()
  expect(screen.getByRole('button', { name: 'Ôn 20 câu đến hạn' })).toBeInTheDocument()
})
