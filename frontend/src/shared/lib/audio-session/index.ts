/**
 * Make the page a music player on iPhone: Web Audio follows the ring/silent switch unless the
 * page's audio session is "playback", the category music apps use.
 *
 * Safari 16.4+ exposes navigator.audioSession. Older iOS has no such API, but a playing
 * <audio> element moves the whole page to the playback category, so a silent loop is
 * started from the same tap that unlocks sound.
 */

type SessionType =
  'auto' | 'playback' | 'transient' | 'transient-solo' | 'ambient' | 'play-and-record'
interface AudioSession {
  type: SessionType
}

function session(): AudioSession | null {
  const candidate = (navigator as Navigator & { audioSession?: AudioSession }).audioSession
  return candidate && typeof candidate === 'object' ? candidate : null
}

let keepAlive: HTMLAudioElement | null = null

function silentWav(seconds = 1, rate = 8000) {
  const samples = seconds * rate
  const view = new DataView(new ArrayBuffer(44 + samples))
  const text = (offset: number, value: string) =>
    [...value].forEach((char, index) => view.setUint8(offset + index, char.charCodeAt(0)))
  text(0, 'RIFF')
  view.setUint32(4, 36 + samples, true)
  text(8, 'WAVE')
  text(12, 'fmt ')
  view.setUint32(16, 16, true)
  view.setUint16(20, 1, true) // PCM
  view.setUint16(22, 1, true) // mono
  view.setUint32(24, rate, true)
  view.setUint32(28, rate, true)
  view.setUint16(32, 1, true)
  view.setUint16(34, 8, true)
  text(36, 'data')
  view.setUint32(40, samples, true)
  for (let index = 0; index < samples; index++) view.setUint8(44 + index, 128) // 8-bit silence
  return new Blob([view.buffer], { type: 'audio/wav' })
}

/** Call from a user tap, before or right after resuming an AudioContext. Never throws. */
export function enablePlaybackSession() {
  try {
    const current = session()
    if (current) {
      if (current.type !== 'play-and-record') current.type = 'playback'
      return
    }
    if (typeof Audio !== 'function' || typeof URL.createObjectURL !== 'function') return
    if (!keepAlive) {
      keepAlive = new Audio(URL.createObjectURL(silentWav()))
      keepAlive.loop = true
      keepAlive.setAttribute('playsinline', '')
      keepAlive.setAttribute('x-webkit-airplay', 'deny')
    }
    void keepAlive.play()?.catch(() => undefined)
  } catch {
    // Sound still works with the silent switch off; nothing to report.
  }
}

/** The microphone needs play-and-record; it also ignores the silent switch. */
export function startRecordingSession() {
  try {
    const current = session()
    if (current) current.type = 'play-and-record'
  } catch {
    // Older Safari picks the category itself when the microphone starts.
  }
}

export function endRecordingSession() {
  try {
    const current = session()
    if (current?.type === 'play-and-record') current.type = 'playback'
  } catch {
    // See startRecordingSession.
  }
}

interface NowPlaying {
  title: string
  artist?: string | null
  coverUrl?: string | null
  hasCover?: boolean
}

/** Lock screen and Control Center show the song, like a music app. */
export function showNowPlaying(track: NowPlaying | null, playing: boolean) {
  try {
    if (!('mediaSession' in navigator) || typeof MediaMetadata !== 'function') return
    navigator.mediaSession.metadata = track
      ? new MediaMetadata({
          title: track.title,
          artist: track.artist ?? '',
          album: 'Unison',
          // Tracks without art get an SVG placeholder, which the lock screen cannot show.
          artwork: track.coverUrl && track.hasCover ? [{ src: track.coverUrl }] : [],
        })
      : null
    navigator.mediaSession.playbackState = track ? (playing ? 'playing' : 'paused') : 'none'
    // The silent loop (older iOS) must not keep the page a "now playing" app when idle,
    // and lock screen buttons must not toggle it instead of the room's music.
    if (keepAlive) {
      if (track && playing) void keepAlive.play()?.catch(() => undefined)
      else keepAlive.pause()
    }
  } catch {
    // Optional platform integration.
  }
}
