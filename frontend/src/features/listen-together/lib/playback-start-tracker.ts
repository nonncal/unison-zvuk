import type { Playback } from '@/entities/room'

export interface PlaybackStarted {
  trackId: string
  revision: number
  msSinceCommand: number
}

interface Armed {
  key: string
  trackId: string
  revision: number
  since: number
  reference: number | null
  last: number | null
}

/** Position jumps larger than this between two samples are seeks or track changes, not progress. */
const JUMP_MS = 1500
const PROGRESS_MS = 100

/**
 * Reports the first real audible progress after a play state, once per (track, revision).
 * `observe` is fed with every playback state, `progress` with engine position samples.
 */
export class PlaybackStartTracker {
  private armed: Armed | null = null
  private done = new Set<string>()

  private emit: (event: PlaybackStarted) => void

  constructor(emit: (event: PlaybackStarted) => void) {
    this.emit = emit
  }

  observe(playback: Playback, now: number) {
    const playing =
      playback.pendingTransition?.nextStatus === 'playing' ||
      (!playback.pendingTransition && playback.status === 'playing')
    if (!playback.trackId || !playing) {
      this.armed = null
      return
    }
    const key = `${playback.trackId}:${playback.playbackRevision}`
    if (this.done.has(key) || this.armed?.key === key) return
    this.armed = {
      key,
      trackId: playback.trackId,
      revision: playback.playbackRevision,
      since: now,
      reference: null,
      last: null,
    }
  }

  progress(positionMs: number, audioPlaying: boolean, now: number) {
    const armed = this.armed
    if (!armed || !audioPlaying || !Number.isFinite(positionMs)) return
    if (armed.last === null || Math.abs(positionMs - armed.last) > JUMP_MS) {
      armed.reference = positionMs
    }
    armed.last = positionMs
    if (armed.reference === null || positionMs - armed.reference < PROGRESS_MS) return
    this.done.add(armed.key)
    this.armed = null
    this.emit({
      trackId: armed.trackId,
      revision: armed.revision,
      msSinceCommand: Math.min(600_000, Math.max(0, Math.round(now - armed.since))),
    })
  }

  reset() {
    this.armed = null
    this.done.clear()
  }
}
