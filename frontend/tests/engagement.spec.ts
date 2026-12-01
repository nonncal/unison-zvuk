import { test, expect } from '@playwright/test'
import { create, guest, select } from './api-support'
test.beforeEach(async ({ request }) =>
  expect((await request.get('/health/ready')).status()).toBe(200),
)
test('room chat reaches everyone at once and survives a reload', async ({ page, browser }) => {
  const invite = await create(page)
  const g = await guest(browser, invite, 'Аня')
  try {
    const hostChat = page.getByRole('region', { name: 'Чат комнаты' }),
      guestChat = g.page.getByRole('region', { name: 'Чат комнаты' })
    await g.page.getByRole('textbox', { name: 'Сообщение' }).fill('Привет из комнаты')
    await g.page.getByRole('button', { name: 'Отправить сообщение' }).click()
    await expect(hostChat).toContainText('Привет из комнаты')
    await expect(hostChat).toContainText('Аня')
    await expect(guestChat).toContainText('Вы')
    await page.getByRole('textbox', { name: 'Сообщение' }).fill('<b>Слышу!</b>')
    await page.getByRole('button', { name: 'Отправить сообщение' }).click()
    await expect(guestChat).toContainText('<b>Слышу!</b>')
    await expect(guestChat.locator('b')).toHaveCount(0)
    await g.page.reload()
    await expect(g.page.getByRole('region', { name: 'Чат комнаты' })).toContainText(
      'Привет из комнаты',
    )
  } finally {
    await g.ctx.close()
  }
})
test('a rating prompt follows a finished song and the average updates for everyone', async ({
  page,
  browser,
}) => {
  const invite = await create(page)
  const g = await guest(browser, invite, 'Аня')
  try {
    await select(page, 'К Элизе')
    await page.getByRole('button', { name: 'Воспроизвести для всех' }).click()
    await expect(page.getByRole('button', { name: 'Пауза для всех' })).toBeVisible({
      timeout: 15000,
    })
    const slider = page.getByRole('slider', { name: 'Общая позиция композиции' })
    await slider.focus()
    await page.keyboard.press('End')
    const prompt = page.getByRole('complementary', { name: 'Оценка песни' })
    await expect(prompt).toContainText('Как вам «К Элизе»?')
    await prompt.getByRole('radio', { name: '5 из 5' }).click()
    await expect(page.getByText('Оценка сохранена')).toBeVisible()
    await expect(prompt).toHaveCount(0)
    const queueBadge = (p: typeof page) =>
      p.locator('.queue-track', { hasText: 'К Элизе' }).locator('.rating-badge')
    await expect(queueBadge(page)).toContainText('5.0')
    await expect(queueBadge(g.page)).toContainText('5.0')
    // The listener heard the same song, so they are asked as well.
    const guestPrompt = g.page.getByRole('complementary', { name: 'Оценка песни' })
    await expect(guestPrompt).toContainText('К Элизе')
    await guestPrompt.getByRole('radio', { name: '3 из 5' }).click()
    await expect(queueBadge(page)).toContainText('4.0')
    await expect(queueBadge(g.page)).toContainText('4.0')
    // The current song can be rated at any time from the player.
    await page
      .getByRole('radiogroup', { name: 'Ваша оценка песни' })
      .getByRole('radio', { name: '2 из 5' })
      .click()
    await expect(page.locator('.now-rating .rating-badge')).toContainText('2.0')
  } finally {
    await g.ctx.close()
  }
})
