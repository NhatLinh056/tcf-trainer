import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { expect, it } from 'vitest'
import { mockApi, renderWithProviders } from '../test/utils'
import Conjugation from './Conjugation'

it('checks a conjugated verb answer with accented letters and advances', async () => {
  mockApi({
    'GET /api/practice/conjugation': () => [
      {
        verb: 'aller', meaning_vi: 'đi', level: 'A2', tense: 'passe_compose',
        tense_label: 'Passé composé', pronoun: 'je', answer: 'suis allé',
        accepted: ['suis allé', 'suis allée'], ipa: 'sɥi ale',
        hint_vi: 'Dùng trợ động từ être.',
      },
      {
        verb: 'faire', meaning_vi: 'làm', level: 'A2', tense: 'subjonctif',
        tense_label: 'Subjonctif présent', pronoun: 'que je', answer: 'fasse',
        accepted: ['fasse'], ipa: 'fas',
        hint_vi: 'Gốc bất quy tắc fass-.',
      },
    ],
  })
  renderWithProviders(<Conjugation />, '/conjugation')
  expect(screen.getByRole('option', { name: 'Plus-que-parfait' })).toBeInTheDocument()
  expect(screen.getByRole('option', { name: 'Impératif' })).toBeInTheDocument()
  expect(await screen.findByText('aller')).toBeInTheDocument()
  await userEvent.type(screen.getByLabelText('je'), 'suis all')
  await userEvent.click(screen.getByRole('button', { name: 'é' }))
  await userEvent.click(screen.getByRole('button', { name: 'Kiểm tra' }))
  expect(await screen.findByText('Đúng rồi')).toBeInTheDocument()
  expect(screen.getByText('/sɥi ale/')).toBeInTheDocument()

  await userEvent.click(screen.getByRole('button', { name: 'Câu tiếp' }))
  expect(await screen.findByText('faire')).toBeInTheDocument()
})

it('offers retrying missed conjugation items at the end of a round', async () => {
  mockApi({
    'GET /api/practice/conjugation': () => [
      {
        verb: 'avoir', meaning_vi: 'có', level: 'A2', tense: 'present',
        tense_label: 'Présent', pronoun: 'nous', answer: 'avons',
        accepted: ['avons'], ipa: 'avɔ̃', hint_vi: 'Động từ bất quy tắc.',
      },
    ],
  })
  renderWithProviders(<Conjugation />, '/conjugation')
  const input = await screen.findByLabelText('nous')
  await userEvent.type(input, 'avez')
  await userEvent.click(screen.getByRole('button', { name: 'Kiểm tra' }))
  expect(await screen.findByText('Chưa đúng')).toBeInTheDocument()
  await userEvent.click(screen.getByRole('button', { name: 'Câu tiếp' }))

  expect(await screen.findByText('Hoàn thành: 0/1 câu đúng')).toBeInTheDocument()
  await userEvent.click(screen.getByRole('button', { name: 'Làm lại 1 câu vừa sai' }))
  expect(await screen.findByText('avoir')).toBeInTheDocument()
  expect(screen.getByText('Câu 1 / 1')).toBeInTheDocument()
})

it('filters drills by ?verb= query param from the verb reference table', async () => {
  let seenVerb = ''
  mockApi({
    'GET /api/practice/conjugation': (url) => {
      seenVerb = url.searchParams.get('verb') ?? ''
      return [{
        verb: 'prendre', meaning_vi: 'lấy', level: 'A2', tense: 'present',
        tense_label: 'Présent', pronoun: 'nous', answer: 'prenons',
        accepted: ['prenons'], ipa: null, hint_vi: 'Bỏ d.',
      }]
    },
  })
  renderWithProviders(<Conjugation />, '/conjugation?verb=prendre')
  expect(await screen.findByText(/Đang luyện riêng động từ/)).toBeInTheDocument()
  expect(seenVerb).toBe('prendre')
})
