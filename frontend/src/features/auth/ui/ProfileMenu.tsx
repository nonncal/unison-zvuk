import { useState } from 'react'
import { useDispatch } from 'react-redux'
import { Link, useMatch, useNavigate } from 'react-router-dom'
import { UserRound } from 'lucide-react'
import {
  useAccount,
  deleteAccount,
  enterAccount,
  refreshAccount,
  useListeningHistoryQuery,
  useSignOutMutation,
} from '@/entities/user'
import { appMode } from '@/shared/config'
import { errorMessage } from '@/shared/lib/errors'
import { Dialog } from '@/shared/ui/Dialog'
import './profile.css'

type FormMode = 'login' | 'register' | 'delete'

function Credentials({
  mode,
  changeMode,
  onDone,
}: {
  mode: FormMode
  changeMode: (value: FormMode) => void
  onDone: () => void
}) {
  const dispatch = useDispatch()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const deleting = mode === 'delete'

  async function submit(event: React.SubmitEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy) return
    const fields = new FormData(event.currentTarget)
    const password = String(fields.get('password') ?? '')
    const email = String(fields.get('email') ?? '').trim()
    const displayName = String(fields.get('displayName') ?? '').trim()
    setBusy(true)
    setError('')
    try {
      if (deleting) await deleteAccount({ password })
      else
        await enterAccount(
          mode,
          mode === 'register' ? { email, password, displayName } : { email, password },
        )
      dispatch(refreshAccount())
      onDone()
    } catch (error) {
      setError(errorMessage(error))
    } finally {
      setBusy(false)
    }
  }

  return (
    <form onSubmit={(event) => void submit(event)}>
      {mode === 'register' && (
        <label className="field">
          Имя в комнате
          <input name="displayName" autoComplete="nickname" required maxLength={32} />
        </label>
      )}
      {!deleting && (
        <label className="field">
          Email
          <input name="email" type="email" autoComplete="username" required maxLength={254} />
        </label>
      )}
      <label className="field">
        {deleting ? 'Подтвердите удаление паролем' : 'Пароль'}
        <input
          name="password"
          type="password"
          autoComplete={mode === 'register' ? 'new-password' : 'current-password'}
          minLength={8}
          maxLength={128}
          required
        />
      </label>
      {error && (
        <p className="error-message" role="alert">
          {error}
        </p>
      )}
      <button
        className={`button full-width ${deleting ? 'button-danger' : 'button-primary'}`}
        disabled={busy}
      >
        {deleting ? 'Удалить аккаунт' : mode === 'register' ? 'Зарегистрироваться' : 'Войти'}
      </button>
      <button
        type="button"
        className="text-link profile-form-switch"
        disabled={busy}
        onClick={() => changeMode(mode === 'login' ? 'register' : 'login')}
        hidden={deleting}
      >
        {mode === 'login' ? 'Регистрация' : 'Уже есть аккаунт? Войти'}
      </button>
    </form>
  )
}

/** Sign-in and registration form for pages that need an account, like the personal space. */
export function SignInForm({ onDone }: { onDone?: () => void }) {
  const [mode, setMode] = useState<FormMode>('login')
  return <Credentials mode={mode} changeMode={setMode} onDone={onDone ?? (() => undefined)} />
}

export function ListeningHistory() {
  const query = useListeningHistoryQuery(undefined, { refetchOnMountOrArgChange: true })
  if (query.isLoading) return <p role="status">Загружаем историю…</p>
  if (query.isError) return <p role="alert">Не удалось загрузить историю.</p>
  if (!query.data?.items.length) return <p>Здесь появятся песни, которые вы слушали в комнатах.</p>
  return (
    <ul className="profile-history">
      {query.data.items.map((item) => (
        <li key={item.trackId}>
          <strong>{item.title}</strong>
          <span>{item.artist}</span>
          <time dateTime={new Date(item.playedAt).toISOString()}>
            {new Date(item.playedAt).toLocaleDateString('ru-RU')}
          </time>
        </li>
      ))}
    </ul>
  )
}

export function ProfileMenu() {
  const { data, isLoading } = useAccount()
  const [signOut, logout] = useSignOutMutation()
  const [dialog, setDialog] = useState<FormMode | 'profile' | 'history' | null>(null)
  const navigate = useNavigate()
  const insideRoom = useMatch('/room/:roomId')
  const user = data?.user
  if (appMode === 'demo' || isLoading) return null

  function endSession() {
    setDialog(null)
    if (insideRoom) navigate('/', { replace: true })
  }

  return (
    <>
      <button
        className="button button-secondary profile-trigger"
        aria-label={user ? `Профиль — ${user.displayName}` : 'Войти в аккаунт'}
        onClick={() => setDialog(user ? 'profile' : 'login')}
      >
        {user ? <span className="profile-initials">{user.initials}</span> : <UserRound size={18} />}
        <span className="profile-label">{user ? 'Профиль' : 'Войти'}</span>
      </button>
      {dialog && (
        <Dialog
          key={dialog}
          title={
            {
              profile: 'Профиль',
              history: 'История прослушивания',
              login: 'Вход в Unison',
              register: 'Регистрация',
              delete: 'Удаление аккаунта',
            }[dialog]
          }
          onClose={() => setDialog(null)}
        >
          {dialog === 'profile' && user && (
            <div className="profile-menu">
              <div className="profile-identity">
                <strong>{user.displayName}</strong>
                <span>{user.email}</span>
              </div>
              <Link className="button button-primary" to="/account" onClick={() => setDialog(null)}>
                Личный кабинет
              </Link>
              <Link
                className="button button-secondary"
                to="/#my-rooms"
                onClick={() => setDialog(null)}
              >
                Мои комнаты
              </Link>
              <button className="button button-secondary" onClick={() => setDialog('history')}>
                История прослушивания
              </button>
              <button
                className="button button-secondary"
                disabled={logout.isLoading}
                onClick={async () => {
                  if (!(await signOut()).error) endSession()
                }}
              >
                Выйти из аккаунта
              </button>
              {logout.error && (
                <p className="error-message" role="alert">
                  Не удалось выйти из аккаунта.
                </p>
              )}
              <button className="text-link" onClick={() => setDialog('delete')}>
                Удалить аккаунт
              </button>
            </div>
          )}
          {dialog === 'history' && <ListeningHistory />}
          {(dialog === 'login' || dialog === 'register' || dialog === 'delete') && (
            <Credentials
              mode={dialog}
              changeMode={setDialog}
              onDone={dialog === 'delete' ? endSession : () => setDialog(null)}
            />
          )}
        </Dialog>
      )}
    </>
  )
}
