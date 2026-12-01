import { useEffect, useState } from 'react'
import { useDispatch, useSelector } from 'react-redux'
import { X } from 'lucide-react'
import { roomActions, roomApi, selectRoomState } from '@/entities/room'
import type { Track } from '@/entities/track'
import { toast } from '@/shared/lib/toast'
import { errorMessage } from '@/shared/lib/errors'
import { ratePrompt, usePromptTrack } from '../model/prompt-store'
import './rate-track.css'
import { StarRating } from '@/shared/ui/Stars'
export function RatePrompt({
  roomId,
  tracks,
  trackId,
  status,
}: {
  roomId: string
  tracks: Track[]
  trackId: string | null
  status: string
}) {
  const dispatch = useDispatch(),
    { ratings } = useSelector(selectRoomState),
    promptId = usePromptTrack(),
    [busy, setBusy] = useState(false)
  useEffect(() => {
    ratePrompt.observe(trackId, status, (id) => Boolean(ratings[id]?.mine))
  }, [trackId, status, ratings])
  useEffect(() => () => ratePrompt.reset(), [roomId])
  const track = tracks.find((t) => t.id === promptId)
  if (!promptId || !track) return null
  async function rate(stars: number) {
    if (busy || !promptId) return
    setBusy(true)
    try {
      const summary = await roomApi.rate(roomId, promptId, stars)
      dispatch(roomActions.ratingChanged(summary))
      ratePrompt.close(promptId)
      toast.show({ key: 'rated', title: 'Оценка сохранена', ttl: 2500, tone: 5 })
    } catch (e) {
      toast.show({ key: 'rate-error', title: errorMessage(e), ttl: 4000, tone: 1 })
    } finally {
      setBusy(false)
    }
  }
  return (
    <aside className="rate-prompt" aria-label="Оценка песни">
      <div className="rate-prompt-head">
        <div>
          <strong>Как вам «{track.title}»?</strong>
          <span>Ваша оценка видна всей комнате как средняя.</span>
        </div>
        <button
          className="icon-button"
          aria-label="Пропустить оценку"
          onClick={() => ratePrompt.close(promptId)}
        >
          <X size={18} />
        </button>
      </div>
      <StarRating
        value={null}
        label={`Оценка песни ${track.title}`}
        onChange={rate}
        disabled={busy}
      />
    </aside>
  )
}
