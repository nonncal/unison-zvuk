import { useState } from 'react'
import { Swords } from 'lucide-react'
import { battleApi, type Snapshot } from '@/entities/room'
import type { Track } from '@/entities/track'
import { errorMessage } from '@/shared/lib/errors'

/** Host picks a song with lyrics and two to four singers. */
export function StartBattle({
  snapshot,
  tracks,
  selected,
  onStarted,
}: {
  snapshot: Snapshot
  tracks: Track[]
  selected?: Track
  onStarted: (value: Snapshot, track: Track) => void
}) {
  const withLyrics = tracks.filter((t) => t.status === 'ready' && t.lyricsUrl),
    [trackId, setTrackId] = useState(selected?.lyricsUrl ? selected.id : (withLyrics[0]?.id ?? '')),
    [singers, setSingers] = useState<string[]>(snapshot.participants.slice(0, 2).map((p) => p.id)),
    [busy, setBusy] = useState(false),
    [error, setError] = useState('')
  // Tracks may load after the dialog opens; fall back to the first song with lyrics.
  const chosen = withLyrics.some((t) => t.id === trackId) ? trackId : (withLyrics[0]?.id ?? '')
  const toggle = (id: string) =>
    setSingers((list) =>
      list.includes(id) ? list.filter((x) => x !== id) : list.length < 4 ? [...list, id] : list,
    )
  if (snapshot.participants.length < 2)
    return (
      <p className="dialog-description">
        Для баттла нужны хотя бы двое. Пригласите друга по ссылке.
      </p>
    )
  if (!withLyrics.length)
    return (
      <p className="dialog-description">
        Нужна песня с текстом в такт музыке. Подтяните её по ссылке или поиску: текст найдётся сам.
      </p>
    )
  return (
    <form
      className="battle-start"
      onSubmit={(e) => {
        e.preventDefault()
        const track = withLyrics.find((t) => t.id === chosen)
        if (!track || singers.length < 2 || busy) return
        setBusy(true)
        setError('')
        battleApi
          .start(snapshot.room.id, { trackId: chosen, singerIds: singers })
          .then((value) => onStarted(value, track))
          .catch((err) => setError(errorMessage(err)))
          .finally(() => setBusy(false))
      }}
    >
      <p className="dialog-description">
        Певцы по очереди поют куплеты. Браузер каждого певца оценивает пение по микрофону, потом
        комната голосует.
      </p>
      <label className="field">
        Песня
        <select value={chosen} onChange={(e) => setTrackId(e.target.value)}>
          {withLyrics.map((t) => (
            <option key={t.id} value={t.id}>
              {t.artist ? `${t.artist} — ${t.title}` : t.title}
            </option>
          ))}
        </select>
      </label>
      <fieldset className="battle-singers">
        <legend>Певцы (от 2 до 4, по порядку выхода)</legend>
        {snapshot.participants.map((p) => (
          <label key={p.id}>
            <input type="checkbox" checked={singers.includes(p.id)} onChange={() => toggle(p.id)} />
            {p.displayName}
            {singers.includes(p.id) && <small>№ {singers.indexOf(p.id) + 1}</small>}
          </label>
        ))}
      </fieldset>
      <button className="button button-primary full-width" disabled={busy || singers.length < 2}>
        <Swords size={18} /> Начать баттл
      </button>
      {error && (
        <p className="error-message" role="alert">
          {error}
        </p>
      )}
    </form>
  )
}
