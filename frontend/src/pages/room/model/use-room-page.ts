import { useCallback, useEffect, useRef, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { useDispatch, useSelector, useStore } from 'react-redux'
import {
  gateway,
  roomActions,
  selectRoomState,
  roomApi,
  type PlayerAction,
  type ReactionEmoji,
} from '@/entities/room'
import type { PlaybackCommand, RoomState } from '@/entities/room'
import {
  audioActions,
  selectAudioState,
  audioEngine,
  useListeningRoom,
} from '@/features/listen-together'
import { reportEvent } from '@/shared/api'
import { AppError, errorMessage } from '@/shared/lib/errors'
import { toast } from '@/shared/lib/toast'
import { showNowPlaying } from '@/shared/lib/audio-session'
import { apiOrigin } from '@/shared/config'
export function useRoomPage() {
  const { roomId = '' } = useParams(),
    navigate = useNavigate(),
    dispatch = useDispatch(),
    store = useStore<{ room: RoomState }>()
  const { snapshot, participantId, connection, error } = useSelector(selectRoomState),
    audio = useSelector(selectAudioState)
  const [dialog, setDialog] = useState<
      | 'library'
      | 'upload'
      | 'import'
      | 'battle'
      | 'invite'
      | 'close'
      | 'rooms'
      | 'create'
      | 'settings'
      | 'rotate'
      | null
    >(null),
    [busy, setBusy] = useState(false),
    [invite, setInvite] = useState(''),
    [copied, setCopied] = useState(false),
    [inviteError, setInviteError] = useState(''),
    [previewSeek, setPreviewSeek] = useState<number | null>(null),
    [allowNotReady, setAllowNotReady] = useState(false),
    [retry, setRetry] = useState(0)
  const toastTimer = useRef(0)
  const { tracks, reloadTracks, selected, transport, position, displayStatus, serverNow } =
    useListeningRoom(roomId, retry)
  useEffect(() => () => clearTimeout(toastTimer.current), [])
  const playing = displayStatus === 'playing'
  useEffect(() => {
    showNowPlaying(
      selected
        ? {
            title: selected.title,
            artist: selected.artist,
            coverUrl: selected.coverUrl
              ? `${apiOrigin}/api/v1/rooms/${roomId}/${selected.coverUrl}`
              : null,
            // Version 0 means no uploaded art: the endpoint serves an SVG placeholder.
            hasCover: !!selected.coverUrl && !/[?&]v=0$/.test(selected.coverUrl),
          }
        : null,
      playing,
    )
  }, [roomId, selected, playing])
  useEffect(() => () => showNowPlaying(null, false), [])
  const known = useRef<{ room: string; ids: Map<string, string> } | null>(null)
  useEffect(() => {
    if (!snapshot || snapshot.room.id !== roomId) return
    const current = new Map(snapshot.participants.map((p) => [p.id, p.displayName]))
    const before = known.current
    known.current = { room: snapshot.room.id, ids: current }
    if (!before || before.room !== snapshot.room.id) return
    snapshot.participants.forEach((p, index) => {
      if (p.id !== participantId && !before.ids.has(p.id))
        toast.show({ key: `join-${p.id}`, title: `${p.displayName} в комнате`, tone: index % 6 })
    })
    before.ids.forEach((name, id) => {
      if (!current.has(id) && id !== participantId)
        toast.show({ key: `left-${id}`, title: `${name} вышел из комнаты`, ttl: 4000 })
    })
  }, [snapshot, roomId, participantId])
  useEffect(() => {
    if (connection !== 'removed') return
    audioEngine.retrySource()
    toast.show({ key: 'removed', title: 'Вас удалили из комнаты', ttl: 8000, tone: 1 })
    navigate('/')
  }, [connection, navigate])
  const me = snapshot?.participants.find((p) => p.id === participantId),
    isHost = me?.id === snapshot?.room.hostParticipantId,
    canEdit = Boolean(isHost || me?.canEdit),
    host = snapshot?.participants.find((p) => p.id === snapshot.room.hostParticipantId)
  const command = useCallback(
    async (value: PlaybackCommand) => {
      const current = store.getState().room.snapshot
      if (!current || !transport.current || busy) return
      setBusy(true)
      dispatch(roomActions.error(null))
      try {
        await transport.current.send(value, current.playback.playbackRevision)
        setAllowNotReady(false)
        if (value.type === 'playback.select') setDialog(null)
      } catch (e) {
        if (e instanceof AppError && e.code === 'NOT_ALL_READY') setAllowNotReady(true)
        else dispatch(roomActions.error(errorMessage(e)))
      } finally {
        setBusy(false)
      }
    },
    [dispatch, busy, store, transport],
  )
  async function playerAction(payload: Omit<PlayerAction, 'expectedPlaybackRevision'>) {
    const current = store.getState().room.snapshot
    if (!current || busy) return
    setBusy(true)
    dispatch(roomActions.error(null))
    try {
      dispatch(
        roomActions.received(
          await roomApi.player(roomId, {
            ...payload,
            expectedPlaybackRevision: current.playback.playbackRevision,
          }),
        ),
      )
    } catch (error) {
      dispatch(roomActions.error(errorMessage(error)))
      transport.current?.snapshot()
    } finally {
      setBusy(false)
    }
  }
  /** A freshly added song goes straight to the room: it plays next or becomes current. */
  async function placeTrack(trackId: string) {
    setDialog(null)
    // The player looks the track up in this list, so it must be fresh before selecting.
    await reloadTracks()
    const current = store.getState().room.snapshot
    if (!current || !transport.current) return
    try {
      if (!current.playback.trackId) {
        await transport.current.send(
          { type: 'playback.select', payload: { trackId } },
          current.playback.playbackRevision,
        )
        toast.show({
          title: 'Песня готова',
          text: 'Нажмите «Воспроизвести», и она зазвучит у всех.',
        })
      } else if (gateway.mode === 'api') {
        dispatch(
          roomActions.received(
            await roomApi.player(roomId, {
              action: 'add',
              trackId,
              expectedPlaybackRevision: current.playback.playbackRevision,
            }),
          ),
        )
        toast.show({ title: 'Песня добавлена в очередь' })
      }
    } catch (error) {
      dispatch(roomActions.error(`Песня в комнате, но не попала в очередь. ${errorMessage(error)}`))
      transport.current?.snapshot()
    }
  }
  const react = (emoji: ReactionEmoji) => {
    try {
      transport.current?.react?.(emoji)
    } catch (error) {
      dispatch(roomActions.error(errorMessage(error)))
    }
  }
  const controlsDisabled =
    !canEdit ||
    connection !== 'connected' ||
    busy ||
    Boolean(
      snapshot?.playback.pendingTransition &&
      snapshot.playback.pendingTransition.effectiveAtServerTimeMs > serverNow,
    )
  async function unlock() {
    try {
      await audioEngine.unlock()
    } catch (e) {
      dispatch(roomActions.error(errorMessage(e)))
    }
  }
  async function openInvite() {
    setDialog('invite')
    setCopied(false)
    setInviteError('')
    try {
      setInvite(await gateway.invite(roomId))
    } catch (e) {
      dispatch(roomActions.error(errorMessage(e)))
    }
  }
  async function rotateInvite() {
    setBusy(true)
    try {
      setInvite((await roomApi.rotate(roomId)).inviteUrl)
      setCopied(false)
      setDialog('invite')
    } catch (e) {
      dispatch(roomActions.error(errorMessage(e)))
    } finally {
      setBusy(false)
    }
  }
  async function copyInvite() {
    try {
      await navigator.clipboard.writeText(invite)
      reportEvent(roomId, { name: 'invite_copied', props: { channel: 'copy' } })
      setCopied(true)
      clearTimeout(toastTimer.current)
      toastTimer.current = window.setTimeout(() => setCopied(false), 2500)
    } catch {
      setInviteError(
        'Не удалось скопировать автоматически. Выделите ссылку и скопируйте её вручную.',
      )
    }
  }
  async function leave(close = false) {
    if (busy || !snapshot) return
    setBusy(true)
    try {
      if (close) {
        await gateway.close(roomId, snapshot.playback.playbackRevision)
        setDialog(null)
      } else {
        await gateway.leave(roomId)
        navigate('/')
      }
    } catch (e) {
      dispatch(roomActions.error(errorMessage(e)))
    } finally {
      setBusy(false)
    }
  }
  useEffect(() => {
    const key = (event: KeyboardEvent) => {
      const target = event.target as HTMLElement
      if (
        event.code === 'Space' &&
        !dialog &&
        !controlsDisabled &&
        selected &&
        !['INPUT', 'TEXTAREA', 'BUTTON', 'A', 'SELECT'].includes(target.tagName)
      ) {
        event.preventDefault()
        void command({
          type: displayStatus === 'playing' ? 'playback.pause' : 'playback.play',
          payload: displayStatus === 'playing' ? {} : { allowNotReady: false },
        } as PlaybackCommand)
      }
    }
    document.addEventListener('keydown', key)
    return () => document.removeEventListener('keydown', key)
  }, [dialog, controlsDisabled, selected, displayStatus, command])
  const allPlaying =
    (snapshot?.participants.length ?? 0) > 1 &&
    snapshot?.participants.every(
      (p) => p.connectionState === 'online' && p.readiness === 'ready',
    ) &&
    audio.state === 'playing' &&
    connection === 'connected'
  const statusText =
    connection === 'reconnecting'
      ? 'Восстанавливаем соединение'
      : audio.state === 'locked' && selected
        ? 'Нужно включить звук'
        : audio.state === 'buffering'
          ? 'Загружаем композицию'
          : displayStatus === 'playing'
            ? allPlaying
              ? 'Слушаете вместе'
              : 'Композиция звучит'
            : displayStatus === 'ended'
              ? 'Композиция закончилась'
              : selected
                ? 'На паузе'
                : 'Выберите трек'

  return {
    roomId,
    snapshot,
    participantId,
    connection,
    error,
    audio,
    tracks,
    dialog,
    setDialog,
    busy,
    invite,
    copied,
    inviteError,
    previewSeek,
    setPreviewSeek,
    allowNotReady,
    setAllowNotReady,
    setRetry,
    position,
    displayStatus,
    isHost,
    canEdit,
    playerAction,
    react,
    selected,
    host,
    reloadTracks,
    placeTrack,
    command,
    controlsDisabled,
    unlock,
    openInvite,
    copyInvite,
    rotateInvite,
    leave,
    statusText,
    retryAudio: () => {
      audioEngine.retrySource()
      transport.current?.snapshot()
    },
    dismissError: () => dispatch(roomActions.error(null)),
    toggleMute: () => dispatch(audioActions.mute()),
    setVolume: (value: number) => dispatch(audioActions.volume(value)),
  }
}
