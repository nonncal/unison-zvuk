/** Letters of a line light up one by one while it is sung. */
export const LETTER_MS = 110
const MIN_LINE_MS = 900

/** Splits text into user-perceived characters, so emoji and accents stay whole. */
export function letters(text: string): string[] {
  if (typeof Intl !== 'undefined' && 'Segmenter' in Intl) {
    const segmenter = new Intl.Segmenter(undefined, { granularity: 'grapheme' })
    return Array.from(segmenter.segment(text), (part) => part.segment)
  }
  return Array.from(text)
}

/**
 * How long the voice takes to sing a line. Lines usually end before the next stamp
 * (a breath or an instrumental), so the run is paced by length and capped by the gap.
 */
export function singingMs(count: number, gapMs: number) {
  const gap = Math.max(gapMs, 1)
  return Math.min(gap * 0.92, Math.max(MIN_LINE_MS, count * LETTER_MS))
}

/** Number of lit letters in a line at a playback position. */
export function litLetters(count: number, startMs: number, nextMs: number, positionMs: number) {
  if (count === 0 || positionMs < startMs) return 0
  const progress = (positionMs - startMs) / singingMs(count, nextMs - startMs)
  return Math.min(count, Math.max(0, Math.ceil(progress * count)))
}

/** Plain text without timing runs evenly across most of the song. */
export function plainLit(count: number, positionMs: number, durationMs: number) {
  if (!durationMs || count === 0) return 0
  const progress = positionMs / (durationMs * 0.9)
  return Math.min(count, Math.max(0, Math.floor(progress * count)))
}
