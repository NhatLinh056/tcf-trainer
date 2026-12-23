import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { expect, it } from 'vitest'
import { mockApi, renderWithProviders } from '../test/utils'
import WordPopover from './WordPopover'

it('lets the learner add an existing dictionary word straight to review', async () => {
  const calls = mockApi({
    'GET /api/vocab/lookup': () => [{
      id: 'vo-b1-travail-0001', fr: 'le congé', vi: 'kỳ nghỉ phép', pos: 'noun', gender: 'm',
      level: 'B1', theme: 'travail', example_fr: 'Je prends un congé.', example_vi: null,
      source: 'content', audio_url: null, human_audio: null,
    }],
    'POST /api/vocab/learn': () => [],
  })
  renderWithProviders(<WordPopover word="congé" onClose={() => {}} />)
  expect(await screen.findByText(/kỳ nghỉ phép/)).toBeInTheDocument()
  await userEvent.click(screen.getByRole('button', { name: 'Thêm vào ôn tập' }))
  expect(await screen.findByText('Đã thêm vào ôn tập')).toBeInTheDocument()
  expect(calls.find((c) => c.path === '/api/vocab/learn')?.body)
    .toMatchObject({ count: 1, entry_ids: ['vo-b1-travail-0001'] })
})

it('shows lexicon IPA/tense/lemma info and saves the base lemma when missing from app dict', async () => {
  const calls = mockApi({
    'GET /api/vocab/lookup': () => [],
    'GET /api/vocab/lexicon': () => ({
      form: 'mangeons', lemma: 'manger', ipa: 'mɑ̃ʒɔ̃', lemma_ipa: 'mɑ̃ʒe',
      pos: 'verb', pos_raw: 'VER', gender: null, level: 'A1',
      verb_info: 'ind:pre:1,imp:pre:1', suggested_fr: 'manger',
    }),
    'POST /api/vocab/personal': () => ({
      id: 'pv-1', fr: 'manger', vi: '', pos: 'verb', gender: null, level: 'A1',
      theme: 'personnel', example_fr: null, example_vi: null, source: 'personal',
      audio_url: null, human_audio: null, ipa: 'mɑ̃ʒe',
    }),
    'POST /api/vocab/personal/pv-1/audio': () => ({
      id: 'pv-1', fr: 'manger', vi: '', pos: 'verb', gender: null, level: 'A1',
      theme: 'personnel', example_fr: null, example_vi: null, source: 'personal',
      audio_url: '/audio/a.wav', human_audio: null, ipa: 'mɑ̃ʒe',
    }),
  })
  renderWithProviders(<WordPopover word="mangeons" onClose={() => {}} />)
  expect(await screen.findByText('/mɑ̃ʒɔ̃/')).toBeInTheDocument()
  expect(screen.getByText(/động từ · A1 · hiện tại \/ mệnh lệnh/)).toBeInTheDocument()
  expect(screen.getByText(/Từ gốc:/)).toBeInTheDocument()
  await userEvent.click(await screen.findByRole('button', { name: 'Thêm « manger » vào sổ từ' }))
  expect(await screen.findByText(/Đã thêm vào sổ từ/)).toBeInTheDocument()
  expect(calls.find((c) => c.path === '/api/vocab/personal')?.body)
    .toMatchObject({ fr: 'manger', vi: '' })
})

it('lets the learner type an inline Vietnamese meaning when saving a new word', async () => {
  const calls = mockApi({
    'GET /api/vocab/lookup': () => [],
    'GET /api/vocab/lexicon': () => null,
    'POST /api/vocab/personal': () => ({
      id: 'pv-2', fr: 'parapluie', vi: 'cái ô', pos: 'noun', gender: 'm', level: 'A2',
      theme: 'personnel', example_fr: null, example_vi: null, source: 'personal',
      audio_url: null, human_audio: null, ipa: null,
    }),
    'POST /api/vocab/personal/pv-2/audio': () => ({
      id: 'pv-2', fr: 'parapluie', vi: 'cái ô', pos: 'noun', gender: 'm', level: 'A2',
      theme: 'personnel', example_fr: null, example_vi: null, source: 'personal',
      audio_url: '/audio/p.wav', human_audio: null, ipa: null,
    }),
  })
  renderWithProviders(<WordPopover word="parapluie" onClose={() => {}} />)
  const input = await screen.findByLabelText('Nghĩa tiếng Việt (tuỳ chọn)')
  await userEvent.type(input, 'cái ô')
  await userEvent.click(screen.getByRole('button', { name: 'Thêm vào sổ từ' }))
  expect(await screen.findByText(/Đã thêm vào sổ từ/)).toBeInTheDocument()
  expect(calls.find((c) => c.path === '/api/vocab/personal')?.body)
    .toMatchObject({ fr: 'parapluie', vi: 'cái ô' })
})
