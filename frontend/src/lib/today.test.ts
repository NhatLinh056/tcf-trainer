import { describe, expect, it } from 'vitest'
import { localDay } from './today'

describe('localDay', () => {
  it('uses the local calendar day, not UTC', () => {
    // 23:30 UTC on 9 January is 06:30 on 10 January in Vietnam.
    expect(localDay(new Date('2027-01-09T23:30:00Z'))).toBe('2027-01-10')
  })

  it('pads month and day', () => {
    expect(localDay(new Date('2027-03-04T05:00:00Z'))).toBe('2027-03-04')
  })
})
