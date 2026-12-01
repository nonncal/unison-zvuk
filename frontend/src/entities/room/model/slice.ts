import { createSlice } from '@reduxjs/toolkit'
import type { PayloadAction } from '@reduxjs/toolkit'
import type { ConnectionState, Snapshot, Reaction, ChatMessage, RatingSummary } from './types'
export interface RoomState {
  snapshot: Snapshot | null
  participantId: string | null
  connection: ConnectionState
  reactions: Reaction[]
  chat: ChatMessage[]
  ratings: Record<string, RatingSummary>
  error: string | null
}
const initialState: RoomState = {
  snapshot: null,
  participantId: null,
  connection: 'idle',
  error: null,
  reactions: [],
  chat: [],
  ratings: {},
}
const room = createSlice({
  name: 'room',
  initialState,
  reducers: {
    received(state, action: PayloadAction<Snapshot>) {
      const incoming = action.payload
      if (
        state.snapshot?.room.id === incoming.room.id &&
        state.snapshot.playback.epoch === incoming.playback.epoch &&
        incoming.playback.playbackRevision < state.snapshot.playback.playbackRevision
      )
        return
      state.snapshot = incoming
    },
    reaction(state, action: PayloadAction<Reaction>) {
      state.reactions = [
        ...state.reactions.filter(
          (r) => r.createdAt > action.payload.createdAt - 5000 && r.id !== action.payload.id,
        ),
        action.payload,
      ].slice(-60)
    },
    chatLoaded(state, action: PayloadAction<ChatMessage[]>) {
      const known = new Set(action.payload.map((m) => m.id))
      state.chat = [...action.payload, ...state.chat.filter((m) => !known.has(m.id))].slice(-100)
    },
    chatReceived(state, action: PayloadAction<ChatMessage>) {
      if (state.chat.some((m) => m.id === action.payload.id)) return
      state.chat = [...state.chat, action.payload].slice(-100)
    },
    ratingsLoaded(state, action: PayloadAction<RatingSummary[]>) {
      state.ratings = Object.fromEntries(action.payload.map((r) => [r.trackId, r]))
    },
    ratingChanged(
      state,
      action: PayloadAction<{
        trackId: string
        total: number
        count: number
        mine?: number | null
      }>,
    ) {
      const { trackId, total, count, mine } = action.payload,
        previous = state.ratings[trackId]
      if (!count) delete state.ratings[trackId]
      else
        state.ratings[trackId] = {
          trackId,
          total,
          count,
          mine: mine === undefined ? previous?.mine : mine,
        }
    },
    membership(state, action: PayloadAction<string>) {
      state.participantId = action.payload
    },
    connection(state, action: PayloadAction<ConnectionState>) {
      state.connection = action.payload
    },
    error(state, action: PayloadAction<string | null>) {
      state.error = action.payload
    },
    reset() {
      return initialState
    },
  },
})

export const roomActions = room.actions
export const roomReducer = room.reducer
export const selectRoomState = (state: { room: RoomState }) => state.room
