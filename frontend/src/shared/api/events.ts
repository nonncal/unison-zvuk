import { appMode } from '@/shared/config'
import type { UaFamily } from '@/shared/lib/analytics'
import { request } from './http'

/** Product analytics events accepted by POST /rooms/{id}/events (strict server allowlist). */
export type ClientEvent =
  | { name: 'invite_copied'; props: { channel: 'copy' | 'share' | 'qr' } }
  | { name: 'audio_unlocked'; props: { engine: 'decoded' | 'native'; uaFamily: UaFamily } }
  | {
      name: 'playback_started'
      props: { trackId: string; revision: number; msSinceCommand: number }
    }
  | { name: 'reconnect_result'; props: { ok: boolean; durationMs: number } }

/** Fire and forget: never throws, never blocks the UI, skipped when there is no backend. */
export function reportEvent(roomId: string, event: ClientEvent): void {
  if (appMode !== 'api') return
  try {
    request<void>(`/rooms/${encodeURIComponent(roomId)}/events`, {
      method: 'POST',
      body: JSON.stringify(event),
      keepalive: true,
    }).catch(() => undefined)
  } catch {
    /* Analytics must never affect the product. */
  }
}
