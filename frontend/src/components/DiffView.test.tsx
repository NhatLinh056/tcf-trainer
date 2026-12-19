import { render } from '@testing-library/react'
import { expect, it } from 'vitest'
import DiffView from './DiffView'

it('renders one element per token with its status', () => {
  const { container } = render(
    <DiffView
      tokens={[
        { expected: 'Je', typed: 'je', status: 'correct' },
        { expected: 'réserver', typed: 'reserver', status: 'wrong' },
        { expected: 'deux', typed: null, status: 'missing' },
        { expected: null, typed: 'ce', status: 'extra' },
      ]}
    />,
  )
  const tokens = [...container.querySelectorAll('.tok')]
  expect(tokens.map((t) => t.classList[1])).toEqual(['correct', 'wrong', 'missing', 'extra'])
  expect(tokens[1].textContent).toContain('réserver')
  expect(tokens[1].textContent).toContain('reserver')
})
