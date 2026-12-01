import { useSyncExternalStore } from 'react'
/**
 * Decides when to ask for a rating: a track that was heard to play and then ended,
 * or was replaced by another one. Kept outside React so effects only report facts.
 */
interface State {
  prompt: string | null
}
let state: State = { prompt: null }
let playing: string | null = null,
  current: string | null = null
const dismissed = new Set<string>()
const listeners = new Set<() => void>()
const emit = () => listeners.forEach((listener) => listener())
function ask(trackId: string, alreadyRated: (id: string) => boolean) {
  if (dismissed.has(trackId) || alreadyRated(trackId) || state.prompt === trackId) return
  state = { prompt: trackId }
  emit()
}
export const ratePrompt = {
  observe(trackId: string | null, status: string, alreadyRated: (id: string) => boolean) {
    // Compare with the track that was heard before this update changes what "heard" means.
    if (trackId !== current) {
      const previous = playing
      current = trackId
      if (previous && previous !== trackId) ask(previous, alreadyRated)
    }
    if (trackId && status === 'playing') playing = trackId
    if (trackId && status === 'ended' && playing === trackId) ask(trackId, alreadyRated)
  },
  close(trackId: string) {
    dismissed.add(trackId)
    if (state.prompt === trackId) {
      state = { prompt: null }
      emit()
    }
  },
  peek(read: (id: string | null) => void) {
    read(state.prompt)
  },
  reset() {
    playing = null
    current = null
    dismissed.clear()
    if (state.prompt) {
      state = { prompt: null }
      emit()
    }
  },
}
export const usePromptTrack = () =>
  useSyncExternalStore(
    (listener) => {
      listeners.add(listener)
      return () => {
        listeners.delete(listener)
      }
    },
    () => state.prompt,
    () => null,
  )
