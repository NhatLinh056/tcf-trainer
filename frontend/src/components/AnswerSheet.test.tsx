import { render, screen } from '@testing-library/react'
import { expect, it } from 'vitest'
import AnswerSheet from './AnswerSheet'

it('says what happened to each question, including those answered earlier today', () => {
  render(<AnswerSheet total={5} skipped={1} at={3} answers={[{ chosen: 1, correct: true }, { chosen: 3, correct: false }]} />)
  expect(screen.getAllByRole('listitem').map((li) => li.getAttribute('aria-label'))).toEqual([
    'Câu 1: đã làm trước đó', 'Câu 2: B, đúng', 'Câu 3: D, sai', 'Câu 4: đang làm', 'Câu 5: chưa làm',
  ])
  expect(screen.getByLabelText('Câu 4: đang làm')).toHaveAttribute('aria-current', 'step')
})
