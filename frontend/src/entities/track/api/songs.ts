import { requestModel, type HTTPModels } from '@/shared/api'
import { normalizeTrack } from './normalize-track'
import type { Track } from '../model/types'

export type SongSource = HTTPModels['ImportTrack']['source']
export type SongCandidate = HTTPModels['SongSearchResult']['items'][number]

const failures: Record<string, string> = {
  IMPORT_INVALID_URL: 'Ссылка недоступна. Нужна обычная публичная страница с песней.',
  IMPORT_NOT_FOUND: 'Ничего не нашли. Уточните название или вставьте ссылку.',
  IMPORT_UNAVAILABLE: 'Источник не отдал песню. Попробуйте другую ссылку или SoundCloud.',
  DURATION_LIMIT: 'Песня длиннее 15 минут.',
  FILE_TOO_LARGE: 'Файл песни больше 50 МБ.',
  UNSUPPORTED_MEDIA: 'Этот формат не поддерживается.',
  ROOM_CLOSED: 'Комната уже закрыта.',
}

export function importFailure(code?: string | null) {
  return (code && failures[code]) || 'Не удалось подтянуть песню. Попробуйте другую ссылку.'
}

function pause(ms: number, signal: AbortSignal) {
  return new Promise<void>((resolve, reject) => {
    const abort = () => {
      clearTimeout(timer)
      reject(new DOMException('Импорт отменён', 'AbortError'))
    }
    const timer = window.setTimeout(() => {
      signal.removeEventListener('abort', abort)
      resolve()
    }, ms)
    signal.addEventListener('abort', abort, { once: true })
  })
}

export const songsApi = {
  search: (roomId: string, query: string, source: SongSource, signal?: AbortSignal) =>
    requestModel(
      'SongSearchResult',
      `/rooms/${roomId}/song-search?${new URLSearchParams({ query, source: source ?? 'youtube' })}`,
      { signal },
    ),
  /** Starts the import and waits until the song is ready (or failed). */
  async import(
    roomId: string,
    query: string,
    source: SongSource,
    signal: AbortSignal,
    onStage?: (stage: 'fetching' | 'processing') => void,
  ): Promise<Track> {
    const started = await requestModel('ImportTrackResult', `/rooms/${roomId}/imports`, {
      method: 'POST',
      body: JSON.stringify({ query, source }),
      signal,
    })
    for (let i = 0; i < 150; i++) {
      signal.throwIfAborted()
      const track = await requestModel('Track', `/rooms/${roomId}/tracks/${started.trackId}`, {
        signal,
      })
      if (track.status === 'ready') return normalizeTrack(track)
      if (track.status === 'failed') throw new Error(importFailure(track.errorCode))
      onStage?.(track.status === 'processing' ? 'processing' : 'fetching')
      await pause(2000, signal)
    }
    throw new Error('Песня ещё готовится. Она появится в подборке, когда будет готова.')
  },
}
