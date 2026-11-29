import { describe, expect, it } from 'vitest'
import { centsOff, detectPitch, frame, scoreVerse, type VoiceFrame } from './voice'
import { turnAt, ranking } from './turns'

const RATE = 44100
function tone(hz: number, amplitude = 0.3, size = 2048) {
  const data = new Float32Array(size)
  for (let i = 0; i < size; i++) data[i] = amplitude * Math.sin((2 * Math.PI * hz * i) / RATE)
  return data
}

describe('voice analysis', () => {
  it('finds the pitch of a sung note', () => {
    expect(detectPitch(tone(220), RATE)).toBeCloseTo(220, -0.5)
    expect(detectPitch(tone(440), RATE)).toBeCloseTo(440, -0.5)
  })
  it('treats silence as no voice', () => {
    expect(frame(new Float32Array(2048), RATE)).toEqual({ voiced: false, pitch: null })
    expect(frame(tone(220, 0.001), RATE).voiced).toBe(false)
  })
  it('measures distance to the nearest note', () => {
    expect(centsOff(440)).toBeCloseTo(0)
    expect(centsOff(440 * 2 ** (0.5 / 12))).toBeCloseTo(50)
  })
})

describe('verse score', () => {
  const held = (hz: number, n: number): VoiceFrame[] =>
    Array.from({ length: n }, () => ({ voiced: true, pitch: hz }))
  const silent = (n: number): VoiceFrame[] =>
    Array.from({ length: n }, () => ({ voiced: false, pitch: null }))

  it('gives zero for silence and a high score for steady in-tune singing', () => {
    expect(scoreVerse([])).toBe(0)
    expect(scoreVerse(silent(100))).toBe(0)
    expect(scoreVerse([...held(220, 40), ...held(246.94, 30), ...silent(30)])).toBeGreaterThan(90)
  })
  it('rewards singing more than mumbling between notes', () => {
    const sliding = Array.from({ length: 70 }, (_, i) => ({
      voiced: true,
      pitch: 200 * 2 ** ((i * 1.37) / 12),
    }))
    const sung = [...held(220, 35), ...held(261.63, 35)]
    expect(scoreVerse(sung)).toBeGreaterThan(scoreVerse([...sliding, ...silent(30)]))
  })
  it('scales with how much of the verse was sung', () => {
    expect(scoreVerse([...held(220, 10), ...silent(90)])).toBeLessThan(
      scoreVerse([...held(220, 50), ...silent(50)]),
    )
  })
})

describe('turns', () => {
  const battle = {
    turns: [
      { singerId: 'a', startMs: 1000, endMs: 5000 },
      { singerId: 'b', startMs: 5000, endMs: 9000 },
    ],
    singers: [
      { participantId: 'a', displayName: 'A', total: 50, singingScore: 50 },
      { participantId: 'b', displayName: 'B', total: 70, singingScore: 30 },
    ],
  }
  it('finds the verse at a position', () => {
    expect(turnAt(battle, 500)).toBe(-1)
    expect(turnAt(battle, 1000)).toBe(0)
    expect(turnAt(battle, 5000)).toBe(1)
    expect(turnAt(battle, 9000)).toBe(-1)
  })
  it('ranks by total', () => {
    expect(ranking(battle).map((s) => s.participantId)).toEqual(['b', 'a'])
  })
})
