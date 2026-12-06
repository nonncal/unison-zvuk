import { expect, type Page, type Browser } from '@playwright/test'
import { observePreparedAudio } from './audio-observation'
export interface InstrumentedWindow extends Window {
  __audio?: Pick<
    HTMLMediaElement,
    'currentTime' | 'paused' | 'readyState' | 'src' | 'playbackRate' | 'seeking'
  >
  __sockets?: WebSocket[]
  __clock?: unknown[]
}
export async function instrument(page: Page) {
  await page.addInitScript(observePreparedAudio)
  await page.addInitScript(() => {
    const w = window as InstrumentedWindow
    const play = HTMLMediaElement.prototype.play
    HTMLMediaElement.prototype.play = function () {
      w.__audio = this
      return play.call(this)
    }
    const NativeSocket = window.WebSocket
    w.__sockets = []
    window.WebSocket = class extends NativeSocket {
      constructor(url: string | URL, protocols?: string | string[]) {
        super(url, protocols)
        w.__sockets!.push(this)
        w.__clock = []
        this.addEventListener('message', (event) => {
          const m = JSON.parse(event.data)
          if (m.type === 'clock.reply')
            w.__clock!.push({
              ...m.payload,
              received: Date.now(),
              perfEpoch: performance.timeOrigin + performance.now(),
            })
        })
      }
    }
  })
}
export async function create(page: Page) {
  await instrument(page)
  await page.goto('/')
  await expect(page.getByText('Локальная демоверсия', { exact: false })).toHaveCount(0)
  await page.getByRole('button', { name: 'Создать комнату', exact: true }).click()
  await expect(page.getByRole('dialog')).toBeVisible()
  const name = page.getByLabel('Как вас зовут')
  if (await name.isVisible()) await name.fill('Кирилл')
  for (let attempt = 0; attempt < 2; attempt++) {
    const [response] = await Promise.all([
      page.waitForResponse(
        (r) => new URL(r.url()).pathname === '/api/v1/rooms' && r.request().method() === 'POST',
      ),
      page
        .getByRole('dialog')
        .getByRole('button', { name: 'Создать комнату', exact: true })
        .click(),
    ])
    if (response.status() === 429 && attempt === 0) {
      await page.waitForTimeout(
        Math.min(60, Number(response.headers()['retry-after']) || 60) * 1000,
      )
      continue
    }
    expect(response.status()).toBe(201)
    break
  }
  await expect(page.getByRole('button', { name: 'Сменить комнату' })).toBeVisible()
  await page.getByRole('button', { name: 'Пригласить друга' }).click()
  await expect(page.getByLabel('Ссылка-приглашение')).toHaveValue(/#invite=/)
  const invite = await page.getByLabel('Ссылка-приглашение').inputValue()
  await page.getByRole('button', { name: 'Закрыть окно' }).click()
  return invite
}
export async function guest(browser: Browser, invite: string, name = 'Аня', compact = false) {
  const ctx = await browser.newContext(compact ? { viewport: { width: 800, height: 600 } } : {})
  const page = await ctx.newPage()
  await instrument(page)
  await page.goto(invite)
  await page.getByLabel('Как вас зовут').fill(name)
  await page.getByRole('button', { name: 'Войти и включить звук' }).click()
  await expect(page).toHaveURL(/\/room\//)
  return { ctx, page }
}
const fixtures: Record<string, string> = {
  'demo-1': 'tests/fixtures/demo-1.wav',
  'demo-2': 'tests/fixtures/demo-2.wav',
  'Tone with lyrics': 'tests/fixtures/tone-with-lyrics.mp3',
}
/** The upload dialog closes by itself once the song is ready and placed in the room. */
export async function uploaded(page: Page) {
  await expect(page.getByRole('dialog')).toHaveCount(0, { timeout: 90000 })
}
/** Rooms start empty, so tests bring their own audio the way a listener would. */
export async function upload(page: Page, title = 'demo-1') {
  await page.getByRole('button', { name: 'Загрузить файл' }).first().click()
  await page.getByLabel('Выберите аудиофайл').setInputFiles(fixtures[title])
  await uploaded(page)
}
/** Upload a song with an .lrc file, the way a listener brings karaoke lyrics. */
export async function uploadWithLyrics(page: Page, lrc: string, title = 'demo-1') {
  await page.getByRole('button', { name: 'Загрузить файл' }).first().click()
  await page.getByLabel('Файл с текстом песни').setInputFiles({
    name: 'song.lrc',
    mimeType: 'text/plain',
    buffer: Buffer.from(lrc, 'utf-8'),
  })
  await page.getByLabel('Выберите аудиофайл').setInputFiles(fixtures[title])
  await uploaded(page)
}
/** Upload each song and put it into the shared queue. */
export async function fillQueue(page: Page, titles: string[]) {
  for (const title of titles) {
    await upload(page, title)
    await expect(page.locator('.queue-track', { hasText: title })).toHaveCount(1)
  }
  await expect(page.locator('.queue-list li')).toHaveCount(titles.length)
}
export async function select(page: Page, title = 'demo-1') {
  await page.getByRole('button', { name: 'Треки комнаты' }).click()
  const choose = page.getByRole('button', { name: `Выбрать ${title}`, exact: true })
  if (!(await choose.isVisible().catch(() => false)) && fixtures[title]) {
    await page.getByRole('button', { name: 'Закрыть окно' }).click()
    await upload(page, title)
    await page.getByRole('button', { name: 'Треки комнаты' }).click()
  }
  await choose.click()
  await expect(page.getByRole('heading', { name: title, exact: true })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Воспроизвести для всех' })).toBeEnabled()
  await waitReady(page)
}
export async function waitReady(page: Page) {
  const roomId = new URL(page.url()).pathname.split('/').at(-1)
  await expect
    .poll(async () => {
      const response = await page.request.get(`/api/v1/rooms/${roomId}`)
      const snapshot = await response.json()
      return snapshot.participants.every(
        (p: {
          connectionState: string
          readiness: { state: string; bufferedAheadMs: number; autoplayAllowed: boolean } | null
        }) =>
          p.connectionState === 'online' &&
          p.readiness?.state === 'ready' &&
          p.readiness.autoplayAllowed &&
          p.readiness.bufferedAheadMs >= 3000,
      )
    })
    .toBe(true)
}
export async function media(page: Page) {
  return page.evaluate(() => {
    const a = (window as InstrumentedWindow).__audio
    return {
      position: (a?.currentTime ?? 0) * 1000,
      paused: a?.paused,
      ready: a?.readyState ?? 0,
      source: a?.src ?? '',
    }
  })
}
export async function close(page: Page) {
  await page.getByRole('button', { name: 'Закрыть комнату для всех' }).first().click()
  await page.getByRole('button', { name: 'Закрыть для всех', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Комната закрыта.' })).toBeVisible()
}
