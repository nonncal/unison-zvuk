import { useMemo } from 'react'
import { letters, litLetters, plainLit } from '../lib/running-letters'
import { useSmoothPosition } from '../lib/use-smooth-position'

const reducedMotion = () =>
  typeof matchMedia === 'function' && matchMedia('(prefers-reduced-motion: reduce)').matches

function Letters({ parts, lit }: { parts: string[]; lit: number }) {
  return (
    <>
      {parts.map((part, i) => (
        <span
          key={i}
          className={i < lit ? (i === lit - 1 ? 'letter lit fresh' : 'letter lit') : 'letter'}
        >
          {part}
        </span>
      ))}
    </>
  )
}

/** The current synced line: its letters light up as the line is sung. */
export function RunningLine({
  text,
  startMs,
  nextMs,
  positionMs,
  playing,
}: {
  text: string
  startMs: number
  nextMs: number
  positionMs: number
  playing: boolean
}) {
  const parts = useMemo(() => letters(text), [text]),
    now = useSmoothPosition(positionMs, playing, !reducedMotion()),
    lit = litLetters(parts.length, startMs, nextMs, now)
  return (
    <span className="running" aria-label={text}>
      <span aria-hidden="true">
        <Letters parts={parts} lit={lit} />
      </span>
    </span>
  )
}

/**
 * Text without timestamps runs letter by letter across the whole song. It can be long
 * (up to 20 000 characters), so it renders three runs of text and follows the shared
 * position updates instead of every frame.
 */
export function RunningPlain({
  text,
  positionMs,
  durationMs,
}: {
  text: string
  positionMs: number
  durationMs: number
}) {
  const parts = useMemo(() => letters(text), [text]),
    lit = plainLit(parts.length, positionMs, durationMs)
  return (
    <p className="plain running" aria-label={text}>
      <span aria-hidden="true">
        <span className="letter lit">{parts.slice(0, Math.max(lit - 1, 0)).join('')}</span>
        {lit > 0 && <span className="letter lit fresh">{parts[lit - 1]}</span>}
        <span className="letter">{parts.slice(lit).join('')}</span>
      </span>
    </p>
  )
}
