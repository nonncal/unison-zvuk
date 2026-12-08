import { describe, expect, it } from 'vitest'
import type { Playback } from '@/entities/room'
import { PlaybackStartTracker, type PlaybackStarted } from './playback-start-tracker'

const playback = (patch: Partial<Playback>): Playback => ({
  roomId: 'room',
  epoch: 'epoch',
  playbackRevision: 1,
  trackId: 'track-a',
  mediaVersion: 'v1',
  status: 'paused',
  positionMs: 0,
  anchorServerTimeMs: 0,
  durationMs: 200000,
  pendingTransition: null,
  ...patch,
})

function setup() {
  const events: PlaybackStarted[] = []
  return { events, tracker: new PlaybackStartTracker((event) => events.push(event)) }
}

describe('PlaybackStartTracker', () => {
  it('reports the first audible progress after a play state once per revision', () => {
    const { events, tracker } = setup()
    tracker.observe(playback({ playbackRevision: 4, status: 'playing' }), 1000)
    tracker.progress(0, false, 1100)
    tracker.progress(0, true, 1200)
    tracker.progress(40, true, 1240)
    expect(events).toEqual([])
    tracker.progress(140, true, 1340)
    expect(events).toEqual([{ trackId: 'track-a', revision: 4, msSinceCommand: 340 }])
    tracker.progress(400, true, 1600)
    tracker.observe(playback({ playbackRevision: 4, status: 'playing' }), 1700)
    tracker.progress(900, true, 2100)
    expect(events).toHaveLength(1)
  })

  it('does not repeat after a reconnect re-delivers the same revision', () => {
    const { events, tracker } = setup()
    const playing = playback({ playbackRevision: 2, status: 'playing', positionMs: 5000 })
    tracker.observe(playing, 0)
    tracker.progress(5000, true, 10)
    tracker.progress(5200, true, 210)
    tracker.observe({ ...playing }, 5000)
    tracker.progress(9000, true, 9000)
    tracker.progress(9300, true, 9300)
    expect(events).toHaveLength(1)
  })

  it('arms a scheduled play and reports again for the next revision', () => {
    const { events, tracker } = setup()
    const scheduled = playback({
      playbackRevision: 7,
      status: 'paused',
      pendingTransition: {
        type: 'play',
        nextStatus: 'playing',
        positionMs: 0,
        effectiveAtServerTimeMs: 2000,
      },
    })
    tracker.observe(scheduled, 1000)
    tracker.progress(0, false, 1500)
    tracker.progress(0, true, 2010)
    tracker.progress(250, true, 2260)
    expect(events).toEqual([{ trackId: 'track-a', revision: 7, msSinceCommand: 1260 }])
    tracker.observe(playback({ playbackRevision: 8, status: 'playing', positionMs: 250 }), 3000)
    tracker.progress(250, true, 3010)
    tracker.progress(400, true, 3160)
    expect(events.map((event) => event.revision)).toEqual([7, 8])
  })

  it('ignores paused states and position jumps from a seek', () => {
    const { events, tracker } = setup()
    tracker.observe(playback({ playbackRevision: 3, status: 'paused' }), 0)
    tracker.progress(1000, true, 100)
    tracker.progress(1300, true, 400)
    expect(events).toEqual([])
    tracker.observe(playback({ playbackRevision: 5, status: 'playing', positionMs: 10000 }), 500)
    tracker.progress(50000, true, 510)
    tracker.progress(10000, true, 520)
    expect(events).toEqual([])
    tracker.progress(10150, true, 670)
    expect(events).toEqual([{ trackId: 'track-a', revision: 5, msSinceCommand: 170 }])
  })

  it('disarms when playback pauses before audio starts', () => {
    const { events, tracker } = setup()
    tracker.observe(playback({ playbackRevision: 9, status: 'playing' }), 0)
    tracker.observe(playback({ playbackRevision: 10, status: 'paused' }), 50)
    tracker.progress(0, true, 60)
    tracker.progress(500, true, 560)
    expect(events).toEqual([])
  })
})
