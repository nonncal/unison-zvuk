import { useEffect, useRef, useState } from 'react'
import { Send } from 'lucide-react'
import { roomActions, roomApi, type ChatMessage, type Participant } from '@/entities/room'
import { useDispatch } from 'react-redux'
import { errorMessage } from '@/shared/lib/errors'
import './room-chat.css'
const clock = (ms: number) =>
  new Date(ms).toLocaleTimeString('ru-RU', { hour: '2-digit', minute: '2-digit' })
export function RoomChat({
  roomId,
  messages,
  participants,
  participantId,
  disabled,
}: {
  roomId: string
  messages: ChatMessage[]
  participants: Participant[]
  participantId: string | null
  disabled: boolean
}) {
  const dispatch = useDispatch(),
    [text, setText] = useState(''),
    [busy, setBusy] = useState(false),
    [error, setError] = useState(''),
    list = useRef<HTMLOListElement>(null),
    stuck = useRef(true)
  useEffect(() => {
    const box = list.current
    if (box && stuck.current) box.scrollTop = box.scrollHeight
  }, [messages.length])
  async function submit(event: React.FormEvent) {
    event.preventDefault()
    const value = text.trim()
    if (!value || busy) return
    setBusy(true)
    setError('')
    try {
      dispatch(roomActions.chatReceived(await roomApi.sendMessage(roomId, value)))
      setText('')
      stuck.current = true
    } catch (e) {
      setError(errorMessage(e))
    } finally {
      setBusy(false)
    }
  }
  const tone = (id: string) =>
    Math.max(
      0,
      participants.findIndex((p) => p.id === id),
    ) % 6
  return (
    <section className="chat" aria-label="Чат комнаты">
      <div className="panel-heading">
        <h2>Чат</h2>
      </div>
      <ol
        className="chat-list"
        ref={list}
        onScroll={(event) => {
          const box = event.currentTarget
          stuck.current = box.scrollHeight - box.scrollTop - box.clientHeight < 40
        }}
      >
        {!messages.length && <li className="chat-empty">Напишите первое сообщение.</li>}
        {messages.map((m) => (
          <li key={m.id} className={`chat-item tone-${tone(m.participantId)}`}>
            <span className="chat-author">
              {m.participantId === participantId ? 'Вы' : m.displayName}
              <time dateTime={new Date(m.createdAt).toISOString()}>{clock(m.createdAt)}</time>
            </span>
            <span className="chat-text">{m.text}</span>
          </li>
        ))}
      </ol>
      <form className="chat-form" onSubmit={(event) => void submit(event)}>
        <input
          aria-label="Сообщение"
          placeholder="Сообщение"
          maxLength={500}
          autoComplete="off"
          value={text}
          disabled={disabled}
          onChange={(event) => setText(event.target.value)}
        />
        <button
          className="icon-button chat-send"
          aria-label="Отправить сообщение"
          disabled={disabled || busy || !text.trim()}
        >
          <Send size={18} />
        </button>
      </form>
      {error && (
        <p className="error-message" role="alert">
          {error}
        </p>
      )}
    </section>
  )
}
