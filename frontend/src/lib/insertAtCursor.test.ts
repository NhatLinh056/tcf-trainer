import { expect, it } from 'vitest'
import { insertAtCursor } from './insertAtCursor'

it('replaces the selection and moves the caret after the insert', () => {
  expect(insertAtCursor('abc', 1, 2, 'é')).toEqual({ value: 'aéc', caret: 2 })
})

it('inserts at the end', () => {
  expect(insertAtCursor('ca', 2, 2, 'ç')).toEqual({ value: 'caç', caret: 3 })
})
