import { expect, it } from 'vitest'
import { ctrlTapTracker } from './ctrlTap'

const key = (k: string, repeat = false) => ({ key: k, repeat })

it('counts a lone Ctrl press and release as a tap', () => {
  const t = ctrlTapTracker()
  t.down(key('Control'))
  expect(t.up(key('Control'))).toBe(true)
})

it('ignores Ctrl used as a modifier', () => {
  const t = ctrlTapTracker()
  t.down(key('Control'))
  t.down(key('c'))
  t.up(key('c'))
  expect(t.up(key('Control'))).toBe(false)
  // The next lone tap still counts.
  t.down(key('Control'))
  expect(t.up(key('Control'))).toBe(true)
})

it('ignores a held Ctrl that auto-repeats and other keys released', () => {
  const t = ctrlTapTracker()
  expect(t.up(key('a'))).toBe(false)
  t.down(key('Control'))
  t.down(key('Control', true))
  expect(t.up(key('Control'))).toBe(false)
})
