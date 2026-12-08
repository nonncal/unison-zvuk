import { describe, expect, it } from 'vitest'
import { uaFamily } from './index'
describe('uaFamily', () => {
  it('detects in-app browsers before the engine they embed', () => {
    expect(
      uaFamily(
        'Mozilla/5.0 (Linux; Android 14) Chrome/124 Mobile Safari/537.36 Telegram-Android/10',
      ),
    ).toBe('telegram')
    expect(uaFamily('Mozilla/5.0 (iPhone) Mobile/15E148 Instagram 320.0')).toBe('instagram')
  })
  it('maps ordinary browsers and falls back to other', () => {
    expect(uaFamily('Mozilla/5.0 (Macintosh) AppleWebKit/605 Version/17 Safari/605.1.15')).toBe(
      'safari',
    )
    expect(uaFamily('Mozilla/5.0 Chrome/124 Safari/537.36 Edg/124')).toBe('edge')
    expect(uaFamily('curl/8')).toBe('other')
    expect(uaFamily('')).toBe('other')
  })
})
