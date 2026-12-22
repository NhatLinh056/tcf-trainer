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
