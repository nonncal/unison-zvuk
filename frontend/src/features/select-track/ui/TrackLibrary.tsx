import { useState } from 'react'
import { Check, Search, Music2, Plus } from 'lucide-react'
import type { Track } from '@/entities/track'
import { formatTime } from '@/shared/lib/time'
import { apiOrigin } from '@/shared/config'
import { Cover } from '@/shared/ui/Cover'
export function Library({
  tracks,
  selected,
  onSelect,
  busy,
  roomId,
  onAdd,
  emptyActions,
}: {
  tracks: Track[]
  selected: string | null
  onSelect: (track: Track) => void
  roomId?: string
  onAdd?: (track: Track) => void
  busy: boolean
  emptyActions?: React.ReactNode
}) {
  const [query, setQuery] = useState('')
  const filtered = tracks.filter((track) =>
    `${track.title} ${track.artist}`.toLocaleLowerCase().includes(query.trim().toLocaleLowerCase()),
  )
  if (!tracks.length)
    return (
      <div className="library-empty">
        <p className="dialog-description">
          В комнате пока нет треков. Загрузите свою песню или добавьте её по ссылке. Она появится у
          всех участников.
        </p>
        {emptyActions && <div className="library-empty-actions">{emptyActions}</div>}
      </div>
    )
  return (
    <div>
      <p className="dialog-description">
        Выберите трек для воспроизведения или добавьте его в очередь.
      </p>
      <label className="search-field">
        <Search size={19} />
        <input
          aria-label="Поиск композиции"
          placeholder="Название или исполнитель"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
        />
      </label>
      <div className="track-list">
        {filtered.map((track) => (
          <div className={`track-row ${selected === track.id ? 'selected' : ''}`} key={track.id}>
            <Cover
              small
              theme={track.cover}
              src={
                track.coverUrl && roomId
                  ? `${apiOrigin}/api/v1/rooms/${roomId}/${track.coverUrl}`
                  : undefined
              }
            />
            <div className="track-description">
              <strong>{track.title}</strong>
              <span>{track.artist}</span>
            </div>
            <span className="track-duration">{formatTime(track.durationMs)}</span>
            {onAdd && (
              <button
                className="track-select"
                disabled={busy || track.status !== 'ready'}
                aria-label={`В очередь ${track.title}`}
                onClick={() => onAdd(track)}
              >
                <Plus size={18} />
              </button>
            )}
            <button
              className="track-select"
              aria-label={`Выбрать ${track.title}`}
              disabled={busy || track.status !== 'ready'}
              onClick={() => onSelect(track)}
            >
              {selected === track.id ? <Check size={19} /> : <Music2 size={19} />}
            </button>
          </div>
        ))}
      </div>
      {!filtered.length && (
        <p className="empty-search">
          Ничего не найдено.
          <br />
          Попробуйте другое название.
        </p>
      )}
    </div>
  )
}
