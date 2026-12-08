// Record the backup demo video: a host on a laptop-sized window and a guest on a phone-sized
// window, two independent browser contexts against a running stack.
//
//   node scripts/record-demo.mjs --origin http://localhost:8080 --track ../backend/catalog/audio/beethoven-fur-elise.mp3 --out ../../unison-runtime/demo
//
// Writes host.webm, guest.webm and, if ffmpeg is installed, demo.mp4 with both side by side.
// The script also prints whether shared play and shared pause reached the guest.
import { chromium } from '@playwright/test'
import { mkdirSync, renameSync } from 'node:fs'
import { spawnSync } from 'node:child_process'
import { join, resolve } from 'node:path'
import { parseArgs } from 'node:util'

const { values } = parseArgs({
  options: {
    origin: { type: 'string', default: 'http://localhost:8080' },
    track: { type: 'string' },
    out: { type: 'string' },
    headed: { type: 'boolean', default: false },
  },
})
if (!values.track) throw new Error('--track <audio file> is required')
if (!values.out) throw new Error('--out <directory outside the repository> is required')
const out = resolve(values.out)
mkdirSync(out, { recursive: true })

const browser = await chromium.launch({
  headless: !values.headed,
  args: ['--autoplay-policy=no-user-gesture-required'],
})
const hostCtx = await browser.newContext({
  baseURL: values.origin,
  viewport: { width: 1280, height: 800 },
  recordVideo: { dir: out, size: { width: 1280, height: 800 } },
})
const guestCtx = await browser.newContext({
  baseURL: values.origin,
  viewport: { width: 390, height: 800 },
  deviceScaleFactor: 2,
  isMobile: true,
  hasTouch: true,
  recordVideo: { dir: out, size: { width: 390, height: 800 } },
})
const pause = (ms) => new Promise((r) => setTimeout(r, ms))
// Web Audio has no <audio> element: watch the shared position slider the listener sees.
const media = async (page) => {
  const read = () =>
    page.evaluate(() =>
      Number(document.querySelector('input[aria-label="Общая позиция композиции"]')?.value ?? NaN),
    )
  const first = await read()
  await pause(1000)
  const second = await read()
  return { positionMs: second, paused: !(second > first) }
}
const host = await hostCtx.newPage()
const guest = await guestCtx.newPage()
const result = {}
try {
  await host.goto('/')
  await pause(800)
  await host.getByRole('button', { name: 'Создать комнату', exact: true }).click()
  const name = host.getByLabel('Как вас зовут')
  if (await name.isVisible()) await name.fill('Ведущий')
  await pause(600)
  await host
    .getByRole('dialog')
    .getByRole('button', { name: 'Создать комнату', exact: true })
    .click()
  await host.getByRole('button', { name: 'Сменить комнату' }).waitFor()
  await pause(800)
  await host.getByRole('button', { name: 'Загрузить файл' }).first().click()
  await host.getByLabel('Выберите аудиофайл').setInputFiles(resolve(values.track))
  await host.getByRole('dialog').waitFor({ state: 'detached', timeout: 120000 })
  await pause(800)
  await host.getByRole('button', { name: 'Пригласить друга' }).click()
  const inviteField = host.getByLabel('Ссылка-приглашение')
  await inviteField.waitFor()
  let invite = ''
  for (let i = 0; i < 50 && !invite.includes('#invite='); i++) {
    invite = await inviteField.inputValue()
    if (!invite.includes('#invite=')) await pause(200)
  }
  if (!invite.includes('#invite=')) throw new Error('Invite link did not appear')
  await pause(1200)
  await host.getByRole('button', { name: 'Закрыть окно' }).click()
  await guest.goto(invite)
  await guest.getByLabel('Как вас зовут').fill('Гость')
  await pause(600)
  await guest.getByRole('button', { name: 'Войти и включить звук' }).click()
  await guest.waitForURL(/\/room\//)
  await pause(1500)
  await host.getByRole('button', { name: 'Воспроизвести для всех' }).click()
  await pause(6000)
  result.playing = { host: await media(host), guest: await media(guest) }
  await host.getByRole('button', { name: 'Пауза для всех' }).click()
  await pause(2500)
  result.paused = { host: await media(host), guest: await media(guest) }
  await pause(1000)
} finally {
  const hostVideo = host.video()
  const guestVideo = guest.video()
  await hostCtx.close()
  await guestCtx.close()
  await browser.close()
  renameSync(await hostVideo.path(), join(out, 'host.webm'))
  renameSync(await guestVideo.path(), join(out, 'guest.webm'))
}
result.sharedPlay = Boolean(result.playing?.guest && !result.playing.guest.paused)
result.sharedPause = Boolean(result.paused?.guest?.paused && result.paused?.host?.paused)
console.log(JSON.stringify(result, null, 2))
const ffmpeg = spawnSync(
  'ffmpeg',
  [
    '-y',
    '-loglevel',
    'error',
    '-i',
    join(out, 'host.webm'),
    '-i',
    join(out, 'guest.webm'),
    '-filter_complex',
    '[1:v]scale=-2:800[g];[0:v][g]hstack=inputs=2,pad=ceil(iw/2)*2:ceil(ih/2)*2[v]',
    '-map',
    '[v]',
    '-c:v',
    'libx264',
    '-pix_fmt',
    'yuv420p',
    join(out, 'demo.mp4'),
  ],
  { stdio: 'inherit' },
)
if (ffmpeg.status === 0) console.log(`wrote ${join(out, 'demo.mp4')}`)
