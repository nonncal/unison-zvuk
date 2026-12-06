import { randomUUID } from 'node:crypto'
import { expect, test } from '@playwright/test'
import { close, create, guest, media, select, upload } from './api-support'

test('profile follows the room session and remembers rooms and playback across browsers', async ({
  page,
  browser,
  request,
}) => {
  expect((await request.get('/health/ready')).status()).toBe(200)
  const invite = await create(page)
  const roomUrl = page.url()
  const listener = await guest(browser, invite)
  const returning = await browser.newContext()
  const email = `unison-${randomUUID()}@example.com`
  const password = 'browser-test-only-42'
  try {
    await page.getByRole('button', { name: 'Войти в аккаунт' }).click()
    await page.getByRole('button', { name: 'Регистрация', exact: true }).click()
    const form = page.getByRole('dialog')
    await form.getByLabel('Имя в комнате').fill('Маша Ведущая')
    await form.getByLabel('Email').fill(email)
    await form.getByLabel('Пароль').fill(password)
    await form.getByRole('button', { name: 'Зарегистрироваться' }).click()
    await expect(listener.page.getByText('Маша Ведущая', { exact: true })).toBeVisible()
    await select(page)
    await page.getByRole('button', { name: 'Воспроизвести для всех' }).click()
    await expect.poll(async () => (await media(listener.page)).position).toBeGreaterThan(1000)

    await page.getByRole('button', { name: 'Профиль — Маша Ведущая' }).click()
    await form.getByRole('button', { name: 'Выйти из аккаунта' }).click()
    await expect(page.getByRole('button', { name: 'Войти в аккаунт' })).toBeVisible()

    const otherPage = await returning.newPage()
    await otherPage.goto(new URL('/', roomUrl).href)
    await otherPage.getByRole('button', { name: 'Войти в аккаунт' }).click()
    const login = otherPage.getByRole('dialog')
    await login.getByLabel('Email').fill(email)
    await login.getByLabel('Пароль').fill('incorrect-password')
    await login.getByRole('button', { name: 'Войти', exact: true }).click()
    await expect(login.getByRole('alert')).toHaveText('Неверный email или пароль')
    await login.getByLabel('Пароль').fill(password)
    await login.getByRole('button', { name: 'Войти', exact: true }).click()
    await otherPage.getByRole('button', { name: 'Профиль — Маша Ведущая' }).click()
    await login.getByRole('button', { name: 'История прослушивания' }).click()
    await expect(login.getByText('demo-1', { exact: true })).toBeVisible()
    await login.getByRole('button', { name: 'Закрыть окно' }).click()
    await otherPage.getByRole('region', { name: 'Ваши комнаты' }).getByRole('link').click()
    await expect(otherPage).toHaveURL(roomUrl)
    await expect(otherPage.getByRole('button', { name: 'Пригласить друга' })).toBeVisible()
    await close(otherPage)
  } finally {
    await listener.ctx.close()
    await returning.close()
  }
})

test('the DJ imports an external recommendation and adds the resulting track to the queue', async ({
  page,
}) => {
  await create(page)
  await upload(page)
  const roomId = new URL(page.url()).pathname.split('/').at(-1)
  const response = await page.request.get(`/api/v1/rooms/${roomId}/tracks`)
  const catalog = (await response.json()) as { items: { id: string; title: string }[] }
  const track = catalog.items.find((item) => item.title === 'demo-1')
  expect(track).toBeDefined()
  const remove = page.getByRole('button', { name: 'Убрать demo-1', exact: true })
  // A fresh upload lands in the queue on its own; clear it so the DJ can add it back.
  await remove.click()
  await expect(remove).toHaveCount(0)
  await page.route('**/api/v1/rooms/*/dj', (route) =>
    route.fulfill({
      json: {
        reply: 'Подойдёт знакомая фортепианная пьеса.',
        suggestions: [
          {
            kind: 'external',
            title: 'Für Elise',
            artist: 'Ludwig van Beethoven',
            reason: 'Камерное звучание',
          },
        ],
      },
    }),
  )
  await page.route('**/api/v1/rooms/*/imports', async (route) => {
    expect(route.request().postDataJSON()).toEqual({
      query: 'Ludwig van Beethoven - Für Elise',
      source: 'youtube',
    })
    await route.fulfill({ status: 202, json: { trackId: track!.id, status: 'uploading' } })
  })
  await page.getByText('ИИ-диджей', { exact: true }).click()
  await page.getByRole('button', { name: 'Предложи дальше' }).click()
  await page.getByRole('button', { name: 'Найти и добавить' }).click()
  await expect(page.getByText('Песня добавлена в очередь.', { exact: true })).toBeVisible()
  await expect(remove).toBeVisible()
  await close(page)
})

test('signed-in listener keeps uploads in the personal space and reuses them in a new room', async ({
  page,
}) => {
  const email = `unison-${randomUUID()}@example.com`
  await create(page)
  await page.getByRole('button', { name: 'Войти в аккаунт' }).click()
  await page.getByRole('button', { name: 'Регистрация', exact: true }).click()
  const form = page.getByRole('dialog')
  await form.getByLabel('Имя в комнате').fill('Лена')
  await form.getByLabel('Email').fill(email)
  await form.getByLabel('Пароль').fill('browser-test-only-42')
  await form.getByRole('button', { name: 'Зарегистрироваться' }).click()
  await expect(page.getByRole('button', { name: 'Профиль — Лена' })).toBeVisible()
  await upload(page)
  await close(page)

  await page.goto('/account')
  await expect(page.getByRole('heading', { name: 'Личный кабинет' })).toBeVisible()
  const saved = page.getByRole('region', { name: 'Мои треки' })
  await expect(saved.getByText('demo-1', { exact: true })).toBeVisible()

  await create(page)
  await page.getByRole('button', { name: 'Треки комнаты' }).click()
  const dialog = page.getByRole('dialog')
  await expect(dialog).toContainText('В комнате пока нет треков')
  // One click: the saved song lands in the room and becomes the current track.
  await dialog.getByRole('button', { name: 'Добавить в комнату demo-1' }).click()
  await expect(dialog).toHaveCount(0)
  await expect(page.getByRole('heading', { name: 'demo-1', exact: true })).toBeVisible()
  await page.getByRole('button', { name: 'Воспроизвести для всех' }).click()
  await expect.poll(async () => (await media(page)).position).toBeGreaterThan(1000)

  await page.goto('/account')
  await page.getByRole('button', { name: 'Удалить из библиотеки demo-1' }).click()
  await expect(saved.getByText('demo-1', { exact: true })).toHaveCount(0)
})
