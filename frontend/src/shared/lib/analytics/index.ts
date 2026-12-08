export type UaFamily =
  | 'telegram'
  | 'vk'
  | 'whatsapp'
  | 'instagram'
  | 'chrome'
  | 'safari'
  | 'firefox'
  | 'edge'
  | 'opera'
  | 'yandex'
  | 'samsung'
  | 'other'
// Same order and markers as backend/app/services/analytics.py; only the family leaves the device.
const markers: [UaFamily, string[]][] = [
  ['telegram', ['telegram']],
  ['vk', ['vkandroid', 'vkclient', 'vkapp', 'vk_', 'vkontakte']],
  ['whatsapp', ['whatsapp']],
  ['instagram', ['instagram']],
  ['edge', ['edg/', 'edga/', 'edgios/', 'edge/']],
  ['opera', ['opr/', 'opera', 'opt/']],
  ['yandex', ['yabrowser']],
  ['samsung', ['samsungbrowser']],
  ['firefox', ['firefox/', 'fxios/']],
  ['chrome', ['chrome/', 'crios/']],
  ['safari', ['safari/']],
]
export function uaFamily(userAgent = globalThis.navigator?.userAgent ?? ''): UaFamily {
  const value = userAgent.toLowerCase()
  return markers.find(([, list]) => list.some((marker) => value.includes(marker)))?.[0] ?? 'other'
}
