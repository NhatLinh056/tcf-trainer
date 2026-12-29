import { render, screen } from '@testing-library/react'
import { expect, it } from 'vitest'
import TeacherMark from './TeacherMark'

it.each([
  [10, 10, undefined, 'Excellent !'],
  [8, 10, true, 'Très bien'],
  [5, 10, undefined, 'Assez bien'],
  [7, 10, false, 'Presque !'],
  [2, 10, undefined, 'À revoir'],
])('marks %i/%i (passed: %s) with "%s"', (correct, total, passed, remark) => {
  render(<TeacherMark correct={correct} total={total} passed={passed} />)
  expect(screen.getByText(remark)).toHaveAttribute('lang', 'fr')
})
