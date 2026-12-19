import { expect, it } from 'vitest'
import { tokenize } from './tokenize'

it('keeps apostrophes and hyphens inside words', () => {
  const words = tokenize('L’homme est-il là ?').filter((t) => t.word).map((t) => t.text)
  expect(words).toEqual(['L’homme', 'est-il', 'là'])
})

it('keeps every character so the text can be rebuilt', () => {
  const text = "Bonjour, c'est « super » !\nMerci."
  expect(tokenize(text).map((t) => t.text).join('')).toBe(text)
})
