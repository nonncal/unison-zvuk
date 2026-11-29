import { useEffect, useRef, useState } from 'react'

/**
 * The room position updates a few times a second; letters need every frame.
 * Between updates the position advances with the local clock while music plays.
 */
export function useSmoothPosition(positionMs: number, playing: boolean, enabled: boolean) {
  const running = playing && enabled,
    [now, setNow] = useState(positionMs),
    base = useRef({ position: positionMs, at: 0 })
  useEffect(() => {
    if (!running) return
    base.current = { position: positionMs, at: performance.now() }
    let frame = 0
    const tick = () => {
      const { position, at } = base.current
      // Never run more than one update interval ahead of the shared clock.
      setNow(position + Math.min(performance.now() - at, 400))
      frame = requestAnimationFrame(tick)
    }
    frame = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(frame)
  }, [positionMs, running])
  return running ? now : positionMs
}
