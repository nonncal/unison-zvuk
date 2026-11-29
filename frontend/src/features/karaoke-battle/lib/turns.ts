interface Turn {
  singerId: string
  startMs: number
  endMs: number
}
interface Singer {
  participantId: string
  displayName: string
  total?: number
  singingScore?: number
}

/** Index of the verse being sung at a position, or -1 between verses. */
export function turnAt(battle: { turns: readonly Turn[] }, positionMs: number) {
  return battle.turns.findIndex((t) => positionMs >= t.startMs && positionMs < t.endMs)
}

export function singerName(battle: { singers: readonly Singer[] }, id: string) {
  return battle.singers.find((s) => s.participantId === id)?.displayName ?? 'Певец'
}

export function ranking<T extends Singer>(battle: { singers: readonly T[] }): T[] {
  return [...battle.singers].sort(
    (a, b) => (b.total ?? 0) - (a.total ?? 0) || (b.singingScore ?? 0) - (a.singingScore ?? 0),
  )
}
