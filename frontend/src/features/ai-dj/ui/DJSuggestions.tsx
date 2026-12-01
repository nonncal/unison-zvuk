import type { HTTPModels } from '@/shared/api'

export function DJSuggestions({
  result,
  queued,
  canEdit,
  disabled,
  onAdd,
  onImport,
}: {
  result: HTTPModels['DJResult']
  queued: readonly string[]
  canEdit: boolean
  disabled: boolean
  onAdd: (trackId: string) => void
  onImport: (artist: string, title: string) => void
}) {
  return (
    <div aria-live="polite">
      <p className="dj-reply">{result.reply}</p>
      <ul className="dj-suggestions">
        {result.suggestions.map((item) => {
          const inQueue = item.kind === 'roomTrack' && queued.includes(item.trackId)
          return (
            <li
              key={item.kind === 'roomTrack' ? item.trackId : `${item.artist} – ${item.title}`}
              className={item.kind === 'external' && item.coverUrl ? 'with-cover' : undefined}
            >
              {item.kind === 'external' && item.coverUrl && (
                <img
                  className="dj-cover"
                  src={item.coverUrl}
                  alt=""
                  loading="lazy"
                  referrerPolicy="no-referrer"
                />
              )}
              <strong>{item.title}</strong>
              {item.artist && <span>{item.artist}</span>}
              <p>{item.reason}</p>
              {item.kind === 'external' ? (
                <>
                  <button
                    className="button button-secondary"
                    disabled={disabled || !canEdit}
                    onClick={() => onImport(item.artist, item.title)}
                  >
                    Найти и добавить
                  </button>
                  {!canEdit && (
                    <span className="field-hint">Импорт доступен с правом управления.</span>
                  )}
                </>
              ) : (
                <button
                  className="button button-secondary"
                  disabled={disabled || inQueue}
                  onClick={() => onAdd(item.trackId)}
                >
                  {inQueue ? 'Уже в очереди' : canEdit ? 'В очередь' : 'Предложить'}
                </button>
              )}
            </li>
          )
        })}
      </ul>
    </div>
  )
}

export function DJStatus({ loading, error }: { loading: boolean; error?: string }) {
  if (loading) return <p role="status">Диджей подбирает песни…</p>
  return error ? (
    <p className="error-message" role="alert">
      {error}
    </p>
  ) : null
}
