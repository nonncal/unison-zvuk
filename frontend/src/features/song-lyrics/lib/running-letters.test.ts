import { describe, expect, it } from 'vitest'
import { letters, litLetters, plainLit, singingMs } from './running-letters'

describe('running letters', () => {
  it('keeps emoji and combined characters whole', () => {
    expect(letters('ёж 👍🏽')).toEqual(['ё', 'ж', ' ', '👍🏽'])
  })
  it('lights nothing before the line and everything once it is sung', () => {
    expect(litLetters(10, 1000, 5000, 999)).toBe(0)
    expect(litLetters(10, 1000, 5000, 1001)).toBe(1)
    expect(litLetters(10, 1000, 5000, 1000 + singingMs(10, 4000))).toBe(10)
    expect(litLetters(10, 1000, 5000, 4900)).toBe(10)
  })
  it('paces a short line by its length, not by a long pause after it', () => {
    // 10 letters fill in about a second even if the next line is 20 s later.
    expect(singingMs(10, 20_000)).toBe(1100)
    expect(litLetters(10, 0, 20_000, 550)).toBe(5)
  })
  it('never runs past the next line', () => {
    expect(singingMs(100, 2000)).toBeLessThan(2000)
  })
  it('runs plain text across the song', () => {
    expect(plainLit(100, 0, 100_000)).toBe(0)
    expect(plainLit(100, 45_000, 100_000)).toBe(50)
    expect(plainLit(100, 99_000, 100_000)).toBe(100)
    expect(plainLit(100, 5000, 0)).toBe(0)
  })
})
