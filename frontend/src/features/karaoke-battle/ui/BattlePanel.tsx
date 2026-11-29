import { useEffect, useRef, useState } from 'react'
import { Mic, MicOff, Swords, Trophy, X } from 'lucide-react'
import { battleApi, type Battle, type Snapshot } from '@/entities/room'
import { AppError, errorMessage } from '@/shared/lib/errors'
import { scoreVerse, type VoiceFrame } from '../lib/voice'
import { ranking, singerName, turnAt } from '../lib/turns'
import { useMicrophone } from '../model/use-microphone'
import './battle.css'

const FRAME_MS = 60

export function BattlePanel({
  snapshot,
  battle,
  participantId,
  positionMs,
  playing,
  canEdit,
  onSnapshot,
}: {
  snapshot: Snapshot
  battle: Battle
  participantId: string | null
  positionMs: number
  playing: boolean
  canEdit: boolean
  onSnapshot: (value: Snapshot) => void
}) {
  const roomId = snapshot.room.id,
    mic = useMicrophone(),
    [level, setLevel] = useState(0),
    [error, setError] = useState(''),
    [busy, setBusy] = useState(false),
    [myVote, setMyVote] = useState(''),
    frames = useRef(new Map<number, VoiceFrame[]>()),
    sent = useRef(new Set<string>()),
    previous = useRef(-1)
  const sameTrack = snapshot.playback.trackId === battle.trackId,
    index = sameTrack ? turnAt(battle, positionMs) : -1,
    turn = index >= 0 ? battle.turns[index] : null,
    mine = Boolean(turn && turn.singerId === participantId),
    singer = battle.singers.some((s) => s.participantId === participantId),
    voted = battle.voterIds?.includes(participantId ?? '') ?? false,
    { state: micState, read } = mic

  async function run(action: () => Promise<Snapshot>) {
    setBusy(true)
    setError('')
    try {
      onSnapshot(await action())
    } catch (e) {
      setError(errorMessage(e))
    } finally {
      setBusy(false)
    }
  }

  function submit(turnIndex: number) {
    const key = `${battle.id}:${turnIndex}`,
      collected = frames.current.get(turnIndex)
    if (sent.current.has(key) || !collected?.length) return
    sent.current.add(key)
    const score = scoreVerse(collected)
    battleApi
      .score(roomId, { turnIndex, score })
      .then(onSnapshot)
      .catch((e) => {
        // Already saved (the first response was lost) or the battle is over: nothing to fix.
        if (e instanceof AppError && ['BATTLE_ALREADY_SCORED', 'BATTLE_STAGE'].includes(e.code))
          return
        // Allow a retry on the next stage change or verse.
        sent.current.delete(key)
        setError(errorMessage(e))
      })
  }

  // Sample the microphone while it is this participant's verse and the music plays.
  useEffect(() => {
    if (!mine || !playing || micState !== 'on' || battle.status !== 'singing') return
    const timer = window.setInterval(() => {
      const value = read()
      if (!value) return
      setLevel(value.level)
      const list = frames.current.get(index) ?? []
      list.push({ voiced: value.voiced, pitch: value.pitch })
      frames.current.set(index, list)
    }, FRAME_MS)
    return () => {
      window.clearInterval(timer)
      setLevel(0)
    }
  }, [mine, playing, micState, read, index, battle.status])

  // A verse is scored once the song moves past it.
  useEffect(() => {
    const last = previous.current
    previous.current = index
    if (last >= 0 && last !== index && battle.turns[last]?.singerId === participantId) submit(last)
  })
  useEffect(() => {
    if (battle.status !== 'singing') frames.current.forEach((_, i) => submit(i))
    if (battle.status === 'finished') mic.stop()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [battle.status])

  const leader = ranking(battle)
  return (
    <section className="battle" aria-label="Караоке-баттл">
      <header className="battle-head">
        <h2>
          <Swords size={20} /> Караоке-баттл
        </h2>
        {canEdit && (
          <button
            className="icon-button"
            aria-label="Завершить баттл"
            disabled={busy}
            onClick={() =>
              void run(async () => {
                await battleApi.cancel(roomId)
                return { ...snapshot, battle: null }
              })
            }
          >
            <X size={18} />
          </button>
        )}
      </header>

      {battle.status === 'singing' && (
        <>
          <p className={`battle-now ${mine ? 'battle-mine' : ''}`} role="status" aria-live="polite">
            {!sameTrack
              ? 'Ведущий включает песню баттла…'
              : turn
                ? mine
                  ? 'Твой куплет — пой!'
                  : `Поёт ${singerName(battle, turn.singerId)}`
                : playing
                  ? 'Проигрыш, готовьтесь'
                  : 'Нажмите ▶, чтобы начать'}
          </p>
          <ol className="battle-turns">
            {battle.turns.map((t, i) => (
              <li
                key={i}
                className={`${i === index ? 'now' : ''} ${t.singerId === participantId ? 'own' : ''}`}
              >
                <span>{singerName(battle, t.singerId)}</span>
                {t.score != null && <b>{t.score}</b>}
              </li>
            ))}
          </ol>
          {singer && (
            <div className="battle-mic">
              {mic.state === 'on' ? (
                <>
                  <Mic size={18} />
                  <meter min={0} max={1} value={level} aria-label="Громкость голоса" />
                  <span>Микрофон слушает только ваши куплеты</span>
                </>
              ) : (
                <>
                  <button
                    className="button button-primary"
                    disabled={mic.state === 'starting'}
                    onClick={() => void mic.start()}
                  >
                    <Mic size={18} /> Включить микрофон
                  </button>
                  <span>
                    {mic.state === 'denied' ? (
                      <>
                        <MicOff size={14} /> Нет доступа к микрофону. Разрешите его в браузере.
                      </>
                    ) : (
                      'Лучше в наушниках. Голос никуда не отправляется, браузер считает только очки.'
                    )}
                  </span>
                </>
              )}
            </div>
          )}
          {canEdit && (
            <button
              className="button button-secondary"
              disabled={busy}
              onClick={() => void run(() => battleApi.stage(roomId, 'voting'))}
            >
              К голосованию
            </button>
          )}
        </>
      )}

      {battle.status === 'voting' && (
        <>
          <p className="battle-now" role="status">
            {voted ? 'Голос принят. Можно передумать.' : 'Кто спел лучше? Голосуйте!'}
          </p>
          <div className="battle-vote">
            {battle.singers.map((s) => (
              <button
                key={s.participantId}
                className={`button ${myVote === s.participantId ? 'button-primary' : 'button-secondary'}`}
                disabled={busy || s.participantId === participantId}
                onClick={() =>
                  void run(async () => {
                    const next = await battleApi.vote(roomId, s.participantId)
                    setMyVote(s.participantId)
                    return next
                  })
                }
              >
                {s.displayName}
                <small>{s.singingScore ?? 0} за пение</small>
              </button>
            ))}
          </div>
          <p className="field-hint">Проголосовали: {battle.voterIds?.length ?? 0}</p>
          {canEdit && (
            <button
              className="button button-primary"
              disabled={busy}
              onClick={() => void run(() => battleApi.stage(roomId, 'finished'))}
            >
              Подвести итоги
            </button>
          )}
        </>
      )}

      {battle.status === 'finished' && (
        <>
          <p className="battle-now battle-winner" role="status">
            <Trophy size={20} />
            {battle.winnerId
              ? `Победитель — ${singerName(battle, battle.winnerId)}!`
              : 'Ничья! Победила дружба.'}
          </p>
          <ol className="battle-board">
            {leader.map((s) => (
              <li
                key={s.participantId}
                className={s.participantId === battle.winnerId ? 'win' : ''}
              >
                <strong>{s.displayName}</strong>
                <span>
                  пение {s.singingScore ?? 0} · голоса {s.votes ?? 0}
                </span>
                <b>{s.total ?? 0}</b>
              </li>
            ))}
          </ol>
        </>
      )}

      <p className="battle-rule">
        Очки: средняя оценка пения за куплеты (0–100) и по 20 за каждый голос слушателей.
      </p>
      {error && (
        <p className="error-message" role="alert">
          {error}
        </p>
      )}
    </section>
  )
}
