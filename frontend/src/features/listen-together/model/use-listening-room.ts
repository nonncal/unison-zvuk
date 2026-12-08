import { useCallback, useEffect, useRef, useState, useMemo } from 'react'
import { useDispatch, useSelector, useStore } from 'react-redux'
import { roomActions, selectRoomState, timelineAt, gateway, roomApi } from '@/entities/room'
import type { RoomConnection, RoomState } from '@/entities/room'
import { useRoomTracksQuery, type Track } from '@/entities/track'
import { reportEvent } from '@/shared/api'
import { appMode } from '@/shared/config'
import { uaFamily } from '@/shared/lib/analytics'
import { errorMessage } from '@/shared/lib/errors'
import { audioActions, selectAudioState } from './audio-slice'
import { audioEngine } from '../lib/audio-engine'
import { PlaybackStartTracker } from '../lib/playback-start-tracker'
export function useListeningRoom(roomId: string, retry: number) {
  const dispatch = useDispatch(),
    store = useStore<{ room: RoomState }>()
  const { snapshot, connection } = useSelector(selectRoomState),
    audio = useSelector(selectAudioState)
  const [demoTracks, setTracks] = useState<Track[]>([]),
    [position, setPosition] = useState(0),
    [displayStatus, setDisplayStatus] = useState('empty'),
    [serverNow, setServerNow] = useState(0)
  const transport = useRef<RoomConnection | null>(null)
  const audioPlaying = useRef(false),
    unlockReported = useRef(false)
  const tracker = useMemo(
    () =>
      new PlaybackStartTracker((event) =>
        reportEvent(roomId, { name: 'playback_started', props: event }),
      ),
    [roomId],
  )
  const remoteTracks = useRoomTracksQuery(roomId, {
    skip:
      appMode === 'demo' ||
      !snapshot ||
      snapshot.room.id !== roomId ||
      snapshot.room.status !== 'active',
  })
  const { refetch } = remoteTracks
  const tracks = useMemo(
    () => (appMode === 'api' ? (remoteTracks.data ?? []) : demoTracks),
    [remoteTracks.data, demoTracks],
  )
  const selected = tracks.find((t) => t.id === snapshot?.playback.trackId)
  /** Resolves once the fresh list is in the store, so a new track can be played right away. */
  const reloadTracks = useCallback(async (): Promise<void> => {
    if (appMode === 'api') {
      await refetch()
      return
    }
    await gateway
      .tracks(roomId)
      .then(setTracks)
      .catch((e) => dispatch(roomActions.error(errorMessage(e))))
  }, [roomId, dispatch, refetch])
  useEffect(() => {
    let cancelled = false
    dispatch(roomActions.reset())
    dispatch(roomActions.connection('connecting'))
    gateway
      .restore(roomId)
      .then((membership) => {
        if (cancelled) return
        dispatch(roomActions.membership(membership.participantId))
        dispatch(roomActions.received(membership.snapshot))
        // Chat and ratings arrive live only while connected: reload them on every (re)connect.
        const loadEngagement = () => {
          if (appMode !== 'api' || cancelled) return
          roomApi
            .messages(roomId)
            .then((history) => !cancelled && dispatch(roomActions.chatLoaded(history.items)))
            .catch(() => undefined)
          roomApi
            .ratings(roomId)
            .then((list) => !cancelled && dispatch(roomActions.ratingsLoaded(list.items)))
            .catch(() => undefined)
        }
        loadEngagement()
        let wasConnected = true
        transport.current = gateway.connect(
          roomId,
          membership.participantId,
          (value) => dispatch(roomActions.received(value)),
          (value) => {
            dispatch(roomActions.connection(value))
            if (value === 'connected' && !wasConnected) loadEngagement()
            wasConnected = value === 'connected'
          },
          (value) => dispatch(roomActions.error(value)),
          (reaction) => dispatch(roomActions.reaction(reaction)),
          () => {
            void refetch()
          },
          (event) => {
            if (event.kind === 'chat') dispatch(roomActions.chatReceived(event.message))
            else dispatch(roomActions.ratingChanged(event))
          },
        )
      })
      .catch((e) => {
        if (!cancelled) {
          dispatch(roomActions.error(errorMessage(e)))
          dispatch(roomActions.connection('failed'))
        }
      })
    return () => {
      cancelled = true
      transport.current?.dispose()
      transport.current = null
    }
  }, [roomId, dispatch, retry, refetch])
  useEffect(() => {
    if (snapshot?.room.id === roomId) reloadTracks()
  }, [snapshot?.room.id, snapshot?.playback.trackId, roomId, reloadTracks])
  useEffect(() => {
    unlockReported.current = false
    audioPlaying.current = false
    tracker.reset()
    return audioEngine.listen(
      {
        state: (value) => {
          audioPlaying.current = value === 'playing'
          if ((value === 'ready' || value === 'playing') && !unlockReported.current) {
            unlockReported.current = true
            reportEvent(roomId, {
              name: 'audio_unlocked',
              props: { engine: audioEngine.kind, uaFamily: uaFamily() },
            })
          }
          dispatch(audioActions.state(value))
        },
        position: (value) => {
          tracker.progress(value, audioPlaying.current, transport.current?.now() ?? Date.now())
          dispatch(audioActions.position(value))
        },
        ready: (value, bufferedMs) => {
          const p = store.getState().room.snapshot?.playback
          if (p?.trackId && p.mediaVersion)
            transport.current?.readiness({
              trackId: p.trackId,
              mediaVersion: p.mediaVersion,
              state: value,
              bufferedAheadMs: bufferedMs,
              autoplayAllowed: value !== 'autoplayBlocked',
            })
        },
      },
      () => transport.current?.now() ?? Date.now(),
    )
  }, [dispatch, roomId, store, tracker])
  useEffect(() => {
    const timer = window.setInterval(() => {
      const measurement = audioEngine.measurement()
      if (measurement) transport.current?.telemetry?.(measurement)
    }, 6000)
    return () => clearInterval(timer)
  }, [roomId])
  useEffect(() => {
    audioEngine.setVolume(audio.volume, audio.muted)
    try {
      localStorage.setItem('unison:volume', String(audio.volume))
    } catch {
      /* Local volume still works when persistence is unavailable. */
    }
  }, [audio.volume, audio.muted])
  useEffect(() => {
    if (!snapshot) return
    if (snapshot.room.status !== 'active') {
      audioEngine.pauseForConnection()
      return
    }
    tracker.observe(snapshot.playback, transport.current?.now() ?? Date.now())
    void audioEngine.update(snapshot.playback, selected, () => gateway.audioUrl(roomId, selected!))
  }, [snapshot, selected, roomId, tracker])
  useEffect(() => {
    if (!snapshot || !snapshot.playback.trackId) return
    const nextId = snapshot.playlist?.nextTrackId
    const next = tracks.find((t) => t.id === nextId)
    if (next && next.id !== selected?.id)
      void audioEngine.preload(next, () => gateway.audioUrl(roomId, next))
  }, [snapshot, tracks, selected?.id, roomId, audio.state])
  useEffect(() => {
    if (connection === 'connected') {
      audioEngine.resumeForConnection()
      return
    }
    const timer = window.setTimeout(
      () => audioEngine.pauseForConnection(),
      connection === 'closed' ? 0 : 3000,
    )
    return () => clearTimeout(timer)
  }, [connection])
  useEffect(() => {
    const update = () => {
      if (snapshot) {
        const now = transport.current?.now() ?? Date.now()
        if (snapshot.playback.pendingTransition) setServerNow(now)
        const value = timelineAt(snapshot.playback, now)
        setPosition(value.positionMs)
        setDisplayStatus(value.status)
      }
    }
    const timer = window.setInterval(update, 250)
    update()
    return () => clearInterval(timer)
  }, [snapshot])

  useEffect(() => {
    if (remoteTracks.error && 'message' in remoteTracks.error)
      dispatch(roomActions.error(remoteTracks.error.message ?? 'Не удалось загрузить подборку'))
  }, [remoteTracks.error, dispatch])

  return { tracks, reloadTracks, selected, transport, position, displayStatus, serverNow }
}
