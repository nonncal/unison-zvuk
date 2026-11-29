import { useEffect, useRef, useState } from 'react'
import { Link2, LoaderCircle, Plus, Search, X } from 'lucide-react'
import { songsApi, type SongCandidate, type SongSource, type Track } from '@/entities/track'
import { errorMessage } from '@/shared/lib/errors'
import './import-song.css'

const isLink = (value: string) => /^https?:\/\//i.test(value.trim())
const minutes = (ms?: number | null) =>
  ms ? `${Math.floor(ms / 60000)}:${String(Math.round(ms / 1000) % 60).padStart(2, '0')}` : ''

export function ImportSong({ roomId, onDone }: { roomId: string; onDone: (track: Track) => void }) {
  const [query, setQuery] = useState(''),
    [source, setSource] = useState<NonNullable<SongSource>>('youtube'),
    [results, setResults] = useState<SongCandidate[] | null>(null),
    [searching, setSearching] = useState(false),
    [importing, setImporting] = useState(''),
    [stage, setStage] = useState<'fetching' | 'processing'>('fetching'),
    [done, setDone] = useState(''),
    [error, setError] = useState('')
  const controller = useRef<AbortController | null>(null)
  useEffect(() => () => controller.current?.abort(), [])
  const link = isLink(query)

  async function find() {
    const text = query.trim()
    if (text.length < 2 || searching) return
    setSearching(true)
    setError('')
    setResults(null)
    try {
      setResults((await songsApi.search(roomId, text.slice(0, 100), source)).items)
    } catch (e) {
      setError(errorMessage(e))
    } finally {
      setSearching(false)
    }
  }

  async function add(value: string, label: string) {
    if (importing) return
    const abort = new AbortController()
    controller.current = abort
    setImporting(label)
    setStage('fetching')
    setDone('')
    setError('')
    try {
      const track = await songsApi.import(roomId, value, source, abort.signal, setStage)
      setDone(
        `«${track.title}» в подборке${track.lyricsUrl ? ', текст песни нашёлся' : ', текста не нашлось'}.`,
      )
      setQuery('')
      setResults(null)
      onDone(track)
    } catch (e) {
      if (!(e instanceof DOMException && e.name === 'AbortError')) setError(errorMessage(e))
    } finally {
      setImporting('')
    }
  }

  return (
    <div className="import-song">
      <p className="dialog-description">
        Вставьте ссылку на песню (YouTube, SoundCloud, Bandcamp, VK и другие сайты) или напишите
        название. Текст песни подтянется сам, если он есть в открытой базе LRCLIB.
      </p>
      <form
        className="import-form"
        onSubmit={(e) => {
          e.preventDefault()
          if (link) void add(query.trim(), 'песню по ссылке')
          else void find()
        }}
      >
        <label className="field">
          Ссылка или название
          <input
            autoFocus
            value={query}
            maxLength={500}
            placeholder="https://… или «Кино — Группа крови»"
            disabled={Boolean(importing)}
            onChange={(e) => setQuery(e.target.value)}
          />
        </label>
        {!link && (
          <div className="import-source" role="group" aria-label="Где искать">
            {(['youtube', 'soundcloud'] as const).map((value) => (
              <button
                key={value}
                type="button"
                aria-pressed={source === value}
                onClick={() => setSource(value)}
              >
                {value === 'youtube' ? 'YouTube' : 'SoundCloud'}
              </button>
            ))}
          </div>
        )}
        <button
          className="button button-primary"
          disabled={query.trim().length < 2 || searching || Boolean(importing)}
        >
          {link ? (
            <Link2 size={18} />
          ) : searching ? (
            <LoaderCircle className="spin" size={18} />
          ) : (
            <Search size={18} />
          )}
          {link ? 'Добавить по ссылке' : 'Найти'}
        </button>
      </form>
      {!link && query.trim().length >= 2 && !importing && (
        <button
          className="text-link import-first"
          onClick={() => void add(query.trim(), `«${query.trim()}»`)}
        >
          Сразу добавить первый результат
        </button>
      )}
      {results && results.length === 0 && <p className="field-hint">Ничего не нашли.</p>}
      {results && results.length > 0 && (
        <ul className="import-results" aria-label="Найденные песни">
          {results.map((item) => (
            <li key={item.url}>
              {item.thumbnailUrl ? (
                <img src={item.thumbnailUrl} alt="" loading="lazy" referrerPolicy="no-referrer" />
              ) : (
                <span className="import-thumb" />
              )}
              <div>
                <strong title={item.title}>{item.title}</strong>
                <span>{[item.artist, minutes(item.durationMs)].filter(Boolean).join(' · ')}</span>
              </div>
              <button
                className="icon-button"
                aria-label={`Добавить ${item.title}`}
                disabled={Boolean(importing)}
                onClick={() => void add(item.url, `«${item.title}»`)}
              >
                <Plus size={20} />
              </button>
            </li>
          ))}
        </ul>
      )}
      {importing && (
        <div className="upload-file">
          <LoaderCircle className="spin" size={23} />
          <div>
            <strong>Подтягиваем {importing}</strong>
            <span role="status">
              {stage === 'fetching' ? 'Скачиваем песню и ищем текст…' : 'Готовим звук для комнаты…'}
            </span>
          </div>
          <button
            className="icon-button"
            aria-label="Отменить"
            onClick={() => controller.current?.abort()}
          >
            <X size={20} />
          </button>
        </div>
      )}
      {done && (
        <p className="field-hint" role="status">
          {done}
        </p>
      )}
      {error && (
        <p className="error-message" role="alert">
          {error}
        </p>
      )}
      <p className="field-hint">
        Песня доступна только вашей комнате и удаляется не позднее 24 часов после её завершения.
        Добавляйте то, что вам можно слушать.
      </p>
    </div>
  )
}
