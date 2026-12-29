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
          last_day: '2027-01-09', grammar_note_id: 'gn-subj', grammar_note_title: 'Subjonctif',
        },
        {
          question_id: 'li-1', section: 'listening', level: 'A2', topic: 'voyage',
          format: 'announcement', prompt: 'Où va le train ?', wrong_count: 1,
          last_day: '2027-01-08', grammar_note_id: null, grammar_note_title: null,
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

  await userEvent.click(screen.getByRole('button', { name: 'Luyện lại 1 câu sai' }))
  expect(await screen.findByText('Câu 1 / 1')).toBeInTheDocument()
})

it('filters mistakes with quick search input', async () => {
  mockApi({
    'GET /api/practice/mistakes': () => [
      {
        question_id: 'st-1', section: 'structures', level: 'B1', topic: 'temps',
        format: null, prompt: 'Il faut que tu ___ ici.', wrong_count: 2,
        last_day: '2027-01-09', grammar_note_id: 'gn-subj', grammar_note_title: 'Subjonctif',
      },
      {
        question_id: 'li-1', section: 'listening', level: 'A2', topic: 'voyage',
        format: 'announcement', prompt: 'Où va le train ?', wrong_count: 1,
        last_day: '2027-01-08', grammar_note_id: null, grammar_note_title: null,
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
        prompt: `Phrase ${i}`, wrong_count: 1, last_day: '2027-01-09', grammar_note_id: null, grammar_note_title: null,
      }))
    },
  })
  renderWithProviders(<Mistakes />, '/mistakes')
  expect(await screen.findByRole('button', { name: 'Luyện lại 130 câu sai' })).toBeInTheDocument()
})
