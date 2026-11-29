import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { ArrowRight } from 'lucide-react'
import { gateway, roomApi } from '@/entities/room'
import { useAccount } from '@/entities/user'
import './resume-rooms.css'
type Mine = Awaited<ReturnType<typeof roomApi.mine>>['items']
export function ResumeRooms() {
  const { data } = useAccount()
  const userId = data?.user?.id
  const [result, setResult] = useState<{ userId: string | undefined; rooms: Mine }>()
  useEffect(() => {
    if (gateway.mode !== 'api') return
    let active = true
    roomApi
      .mine()
      .then((data) => {
        if (active) setResult({ userId, rooms: data.items })
      })
      .catch(() => undefined)
    return () => {
      active = false
    }
  }, [userId])
  const rooms = result?.userId === userId ? (result?.rooms ?? []) : []
  if (!rooms.length && !userId) return null
  const title = userId
    ? 'Мои комнаты'
    : rooms.length === 1
      ? 'Ваша комната уже открыта'
      : 'Ваши открытые комнаты'
  return (
    <section id="my-rooms" className="resume" aria-label="Ваши комнаты">
      <h2>{title}</h2>
      {!rooms.length && <p className="field-hint">Открытых комнат пока нет.</p>}
      <ul>
        {rooms.map((room, index) => (
          <li key={room.id}>
            <Link to={`/room/${room.id}`} className={`resume-room tone-${index % 6}`}>
              <span className="resume-mark" aria-hidden="true" />
              <span className="resume-text">
                <strong>{room.title}</strong>
                <small>
                  {room.role === 'host' ? 'Вы ведущий' : 'Вы слушатель'}, до {room.capacity} мест
                </small>
              </span>
              <span className="resume-go">
                Вернуться <ArrowRight size={18} />
              </span>
            </Link>
          </li>
        ))}
      </ul>
    </section>
  )
}
