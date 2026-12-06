import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Plus } from 'lucide-react'
import { addLibraryTrack, useAccount, useMyLibraryQuery } from '@/entities/user'
import { errorMessage } from '@/shared/lib/errors'
import { formatTime } from '@/shared/lib/time'

/** The signed-in listener's saved tracks, ready to drop into the current room. */
export function SavedTracks({
  roomId,
  onAdded,
  disabled,
}: {
  roomId: string
  onAdded: (trackId: string) => void
  disabled: boolean
}) {
  const { data: account } = useAccount()
  const signedIn = Boolean(account?.user)
  const library = useMyLibraryQuery(undefined, {
    skip: !signedIn,
    refetchOnMountOrArgChange: true,
  })
  const [pending, setPending] = useState<string | null>(null)
  const [error, setError] = useState('')
  if (!signedIn)
    return (
      <section className="saved-tracks" aria-labelledby="saved-tracks-title">
        <h3 id="saved-tracks-title">Мои треки</h3>
        <p className="field-hint">
          <Link to="/account">Войдите в личный кабинет</Link>, и загруженные песни сохранятся. Их
          можно будет включить в любой следующей комнате.
        </p>
      </section>
    )
  const items = library.data?.items ?? []
  return (
    <section className="saved-tracks" aria-labelledby="saved-tracks-title">
      <h3 id="saved-tracks-title">Мои треки</h3>
      {library.isLoading && <p role="status">Загружаем ваши треки…</p>}
      {library.isError && <p role="alert">Не удалось загрузить ваши треки.</p>}
      {library.isSuccess && !items.length && (
        <p className="field-hint">
          Здесь появятся песни, которые вы загрузили. Они сохраняются в{' '}
          <Link to="/account">личном кабинете</Link>.
        </p>
      )}
      {items.length > 0 && (
        <div className="track-list">
          {items.map((track) => (
            <div className="track-row" key={track.id}>
              <div className="track-description">
                <strong>{track.title}</strong>
                <span>{track.artist}</span>
              </div>
              <span className="track-duration">{formatTime(track.durationMs ?? 0)}</span>
              <button
                className="track-select"
                aria-label={`Добавить в комнату ${track.title}`}
                title="Добавить в комнату и в очередь"
                disabled={disabled || pending !== null}
                onClick={async () => {
                  setPending(track.id)
                  setError('')
                  try {
                    const added = await addLibraryTrack(roomId, track.id)
                    onAdded(added.id)
                  } catch (failure) {
                    setError(errorMessage(failure))
                  } finally {
                    setPending(null)
                  }
                }}
              >
                <Plus size={18} />
              </button>
            </div>
          ))}
        </div>
      )}
      {error && (
        <p className="error-message" role="alert">
          {error}
        </p>
      )}
    </section>
  )
}
