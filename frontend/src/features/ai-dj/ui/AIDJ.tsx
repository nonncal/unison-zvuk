import { useEffect, useId, useRef, useState } from 'react'
import { AudioLines } from 'lucide-react'
import { roomApi, type Snapshot } from '@/entities/room'
import { songsApi } from '@/entities/track'
import { requestModel } from '@/shared/api'
import { errorMessage } from '@/shared/lib/errors'
import { useAskDjMutation, type DJSource } from '../api/dj'
import { DJSuggestions, DJStatus } from './DJSuggestions'
import './dj.css'

const sources: [DJSource, string][] = [
  ['mix', 'Всё сразу'],
  ['room', 'Подборка комнаты'],
  ['youtube', 'YouTube'],
  ['soundcloud', 'SoundCloud'],
]

export function AIDJ({
  snapshot,
  canEdit,
  connected,
  controlsDisabled,
  onSnapshot,
  onImported,
}: {
  snapshot: Snapshot
  canEdit: boolean
  connected: boolean
  controlsDisabled: boolean
  onSnapshot: (snapshot: Snapshot) => void
  onImported: () => void
}) {
  const field = useId()
  const [message, setMessage] = useState('')
  const [source, setSource] = useState<DJSource>('mix')
  const [action, setAction] = useState<{ busy: boolean; text: string; error?: boolean }>({
    busy: false,
    text: '',
  })
  const [ask, result] = useAskDjMutation()
  const importController = useRef<AbortController | null>(null)
  const imported = useRef(new Map<string, string>())
  const roomId = snapshot.room.id
  const error = result.error && ('message' in result.error ? result.error.message : undefined)

  useEffect(() => () => importController.current?.abort(), [])

  async function add(trackId: string) {
    setAction({ busy: true, text: '' })
    try {
      const next = canEdit
        ? await roomApi.player(roomId, {
            action: 'add',
            trackId,
            expectedPlaybackRevision: snapshot.playback.playbackRevision,
          })
        : await roomApi.suggest(roomId, trackId)
      onSnapshot(next)
      setAction({
        busy: false,
        text: canEdit ? 'Песня добавлена в очередь.' : 'Предложение отправлено ведущему.',
      })
    } catch (error) {
      setAction({ busy: false, text: errorMessage(error), error: true })
    }
  }

  async function importSong(artist: string, title: string) {
    const query = `${artist} - ${title}`
    const controller = new AbortController()
    importController.current = controller
    let trackId = imported.current.get(query)
    setAction({ busy: true, text: trackId ? 'Добавляем в очередь…' : 'Ищем песню…' })
    try {
      if (!trackId) {
        const track = await songsApi.import(
          roomId,
          query,
          source === 'soundcloud' ? 'soundcloud' : 'youtube',
          controller.signal,
          (stage) => {
            const text = stage === 'processing' ? 'Обрабатываем аудио…' : 'Загружаем песню…'
            setAction({ busy: true, text })
          },
        )
        trackId = track.id
        imported.current.set(query, trackId)
        onImported()
      }
      const latest = await requestModel('Snapshot', `/rooms/${roomId}`, {
        signal: controller.signal,
      })
      if (!latest.playlist?.trackIds?.includes(trackId)) {
        onSnapshot(
          await roomApi.player(roomId, {
            action: 'add',
            trackId,
            expectedPlaybackRevision: latest.playbackRevision,
          }),
        )
      }
      setAction({ busy: false, text: 'Песня добавлена в очередь.' })
    } catch (error) {
      if (controller.signal.aborted) return
      const prefix = trackId ? 'Песня появится в подборке. ' : ''
      setAction({ busy: false, text: prefix + errorMessage(error), error: true })
    }
  }

  return (
    <details className="dj-panel">
      <summary>
        <AudioLines size={18} aria-hidden="true" /> ИИ-диджей
      </summary>
      <div className="dj-body">
        <form
          onSubmit={(event) => {
            event.preventDefault()
            setAction({ busy: false, text: '' })
            void ask({ roomId, message: message.trim(), source })
          }}
        >
          <label htmlFor={field}>Что хочется послушать?</label>
          <textarea
            id={field}
            value={message}
            rows={2}
            maxLength={500}
            onChange={(event) => setMessage(event.target.value)}
            placeholder="Что-нибудь спокойное под вечер"
          />
          <fieldset className="dj-source">
            <legend>Откуда брать песни</legend>
            {sources.map(([value, label]) => (
              <button
                key={value}
                type="button"
                aria-pressed={source === value}
                onClick={() => setSource(value)}
              >
                {label}
              </button>
            ))}
          </fieldset>
          <button
            className="button button-secondary"
            disabled={!connected || result.isLoading || action.busy}
          >
            Предложи дальше
          </button>
        </form>
        <DJStatus loading={result.isLoading} error={error} />
        {result.data && !result.isLoading && !result.isError && (
          <DJSuggestions
            result={result.data}
            queued={snapshot.playlist?.trackIds ?? []}
            canEdit={canEdit}
            disabled={!connected || action.busy || (canEdit && controlsDisabled)}
            onAdd={(id) => void add(id)}
            onImport={(artist, title) => void importSong(artist, title)}
          />
        )}
        {action.text && <p role={action.error ? 'alert' : 'status'}>{action.text}</p>}
      </div>
    </details>
  )
}
