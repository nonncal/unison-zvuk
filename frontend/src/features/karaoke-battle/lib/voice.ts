/**
 * Scoring a sung verse from the microphone, entirely in the browser.
 *
 * We have no reference melody, so the score measures what can be measured honestly:
 * how much of the verse the singer actually sang, how close the voice sits to real notes
 * (singing holds semitones, speech slides between them) and how steady the notes are.
 */
export interface VoiceFrame {
  /** Loud enough to be a voice. */
  voiced: boolean
  /** Fundamental frequency in Hz, or null if no clear pitch. */
  pitch: number | null
}

const MIN_HZ = 80
const MAX_HZ = 1000
const VOICE_RMS = 0.015
/** Share of a verse a committed singer is audible for (breaths and gaps excluded). */
const FULL_VOICED_SHARE = 0.55

export function rms(samples: Float32Array) {
  let sum = 0
  for (const value of samples) sum += value * value
  return Math.sqrt(sum / (samples.length || 1))
}

/** Autocorrelation pitch detector, good enough for a single voice. */
export function detectPitch(samples: Float32Array, sampleRate: number): number | null {
  const size = samples.length
  const minLag = Math.floor(sampleRate / MAX_HZ)
  const maxLag = Math.min(Math.floor(sampleRate / MIN_HZ), size - 1)
  let energy = 0
  for (let i = 0; i < size; i++) energy += samples[i] * samples[i]
  if (energy === 0) return null
  let bestLag = -1,
    best = 0
  const correlations = new Float32Array(maxLag + 2)
  for (let lag = minLag; lag <= maxLag + 1 && lag < size; lag++) {
    let sum = 0
    for (let i = 0; i + lag < size; i++) sum += samples[i] * samples[i + lag]
    correlations[lag] = sum / energy
  }
  for (let lag = minLag + 1; lag <= maxLag; lag++) {
    const value = correlations[lag]
    // The first strong peak is the period; later peaks are its multiples.
    if (value > 0.5 && value >= correlations[lag - 1] && value >= correlations[lag + 1]) {
      bestLag = lag
      best = value
      break
    }
  }
  if (bestLag < 0 || best < 0.5) return null
  // Parabolic interpolation around the peak for sub-sample accuracy.
  const a = correlations[bestLag - 1],
    b = correlations[bestLag],
    c = correlations[bestLag + 1]
  const shift = (a - c) / (2 * (a - 2 * b + c) || 1)
  return sampleRate / (bestLag + (Number.isFinite(shift) ? shift : 0))
}

export function frame(samples: Float32Array, sampleRate: number): VoiceFrame {
  const voiced = rms(samples) >= VOICE_RMS
  return { voiced, pitch: voiced ? detectPitch(samples, sampleRate) : null }
}

/** Distance in cents from the nearest equal-tempered semitone, 0…50. */
export function centsOff(hz: number) {
  const semitones = 12 * Math.log2(hz / 440)
  return Math.abs(semitones - Math.round(semitones)) * 100
}

const clamp = (value: number) => Math.min(1, Math.max(0, value))

/** Turns the frames of one verse into a 0…100 score. */
export function scoreVerse(frames: VoiceFrame[]): number {
  if (!frames.length) return 0
  const voiced = frames.filter((f) => f.voiced)
  const pitched = voiced.map((f) => f.pitch).filter((p): p is number => p !== null)
  const presence = clamp(voiced.length / frames.length / FULL_VOICED_SHARE)
  if (pitched.length < 3) return Math.round(presence * 40)
  // Random speech lands within 25 cents of a note about half the time; singing far more.
  const onNote = pitched.filter((p) => centsOff(p) <= 25).length / pitched.length
  const tune = clamp((onNote - 0.5) / 0.4)
  let steadyPairs = 0
  for (let i = 1; i < pitched.length; i++)
    if (Math.abs(12 * Math.log2(pitched[i] / pitched[i - 1])) < 0.7) steadyPairs++
  const steady = clamp(steadyPairs / (pitched.length - 1) / 0.8)
  return Math.round(100 * (0.6 * presence + 0.2 * tune + 0.2 * steady) * (0.4 + 0.6 * presence))
}
