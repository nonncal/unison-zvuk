import './account-page.css'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Trash2 } from 'lucide-react'
import { ListeningHistory, ProfileMenu, SignInForm } from '@/features/auth'
import { useAccount, useForgetTrackMutation, useMyLibraryQuery } from '@/entities/user'
import { appMode } from '@/shared/config'
import { formatTime } from '@/shared/lib/time'
import { Brand } from '@/shared/ui/Brand'
import { ThemeToggle } from '@/shared/ui/ThemeToggle'

function MyTracks() {
  const query = useMyLibraryQuery(undefined, { refetchOnMountOrArgChange: true })
  const [forget, forgetting] = useForgetTrackMutation()
  const [pending, setPending] = useState<string | null>(null)
  if (query.isLoading) return <p role="status">Загружаем ваши треки…</p>
  if (query.isError) return <p role="alert">Не удалось загрузить ваши треки.</p>
  const items = query.data?.items ?? []
  const failed = forgetting.isError ? (
    <p className="error-message" role="alert">
      Не удалось удалить трек. Попробуйте ещё раз.
    </p>
  ) : null
  if (!items.length)
    return (
      <p className="account-empty">
        Здесь пока пусто. Загрузите файл или добавьте песню по ссылке в любой комнате — трек
        сохранится здесь и будет доступен в следующих комнатах.
      </p>
    )
  return (
    <ul className="account-tracks">
      {items.map((track) => (
        <li key={track.id}>
          <div className="track-description">
            <strong>{track.title}</strong>
            <span>{track.artist || 'Исполнитель не указан'}</span>
          </div>
          <span className="track-duration">{formatTime(track.durationMs ?? 0)}</span>
          <button
            className="track-select"
            aria-label={`Удалить из библиотеки ${track.title}`}
            disabled={forgetting.isLoading && pending === track.id}
            onClick={() => {
              setPending(track.id)
              void forget(track.id)
            }}
          >
            <Trash2 size={18} />
          </button>
        </li>
      ))}
      {failed}
    </ul>
  )
}

export function Account() {
  const { data, isLoading } = useAccount()
  const user = data?.user
  return (
    <div className="entry-page account-page">
      <header className="site-header">
        <Brand />
        <div className="header-actions">
          <ThemeToggle />
          <ProfileMenu />
        </div>
      </header>
      <main className="account-main">
        <h1>Личный кабинет</h1>
        {appMode !== 'api' ? (
          <p className="entry-description">Личный кабинет работает только с сервером Unison.</p>
        ) : isLoading ? (
          <p role="status">Загружаем профиль…</p>
        ) : !user ? (
          <section className="account-section account-auth">
            <p className="entry-description">
              Войдите или зарегистрируйтесь, чтобы ваши треки сохранялись после закрытия комнаты и
              были под рукой в любой новой комнате.
            </p>
            <SignInForm />
          </section>
        ) : (
          <>
            <section className="account-section">
              <div className="profile-identity">
                <strong>{user.displayName}</strong>
                <span>{user.email}</span>
              </div>
              <Link className="button button-secondary" to="/#my-rooms">
                Мои комнаты
              </Link>
            </section>
            <section className="account-section" aria-labelledby="my-tracks">
              <h2 id="my-tracks">Мои треки</h2>
              <p className="field-hint">
                Песни, которые вы загрузили или добавили по ссылке. Добавить их в комнату можно из
                раздела «Треки» внутри комнаты.
              </p>
              <MyTracks />
            </section>
            <section className="account-section" aria-labelledby="my-history">
              <h2 id="my-history">История прослушивания</h2>
              <ListeningHistory />
            </section>
          </>
        )}
      </main>
    </div>
  )
}
