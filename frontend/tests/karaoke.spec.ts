import { test, expect, type Page } from '@playwright/test'
import { create, guest, select, uploadWithLyrics, waitReady } from './api-support'
test.beforeEach(async ({ request }) =>
  expect((await request.get('/health/ready')).status()).toBe(200),
)
const lyrics = (page: Page) => page.getByRole('region', { name: 'Текст песни' })
const battle = (page: Page) => page.getByRole('region', { name: 'Караоке-баттл' })
const SONG = [
  '[00:01.00]Silent night, holy night',
  '[00:05.00]All is calm, all is bright',
  '[00:09.00]Round yon virgin mother and child',
  '[00:13.00]Holy infant so tender and mild',
  '[00:17.00]Sleep in heavenly peace',
  '[00:21.00]Sleep in heavenly peace',
].join('\n')

test('the current lyric line lights up letter by letter', async ({ page }) => {
  await create(page)
  await uploadWithLyrics(page, SONG)
  await select(page, 'demo-1')
  await page.getByRole('button', { name: 'Воспроизвести для всех' }).click()
  const line = lyrics(page).locator('li[aria-current="true"]')
  await expect(line).toContainText('Silent night', { timeout: 15000 })
  await expect(line.locator('.letter.lit').first()).toBeVisible()
  // Letters keep lighting up while the line is sung, and the whole text stays readable.
  const before = await line.locator('.letter.lit').count()
  await expect
    .poll(() => line.locator('.letter.lit').count(), { timeout: 5000 })
    .toBeGreaterThan(before)
  await expect(line).toHaveAttribute('aria-current', 'true')
})

test('a karaoke battle runs from verses to votes to a winner', async ({ page, browser }) => {
  const invite = await create(page)
  const friend = await guest(browser, invite)
  await uploadWithLyrics(page, SONG)
  await select(page, 'demo-1')
  await page.getByRole('button', { name: 'Караоке-баттл' }).click()
  await expect(page.getByRole('dialog').getByLabel('Песня')).toHaveValue(/.+/)
  await page.getByRole('dialog').getByRole('button', { name: 'Начать баттл' }).click()
  await expect(battle(page)).toBeVisible()
  await expect(battle(friend.page)).toBeVisible()
  await expect(battle(friend.page).locator('.battle-turns li').first()).toContainText('Кирилл')
  await waitReady(page)
  await page.getByRole('button', { name: 'Воспроизвести для всех' }).click()
  await expect(battle(page).locator('.battle-now')).toContainText(/Твой куплет|Поёт|Проигрыш/, {
    timeout: 15000,
  })
  await battle(page).getByRole('button', { name: 'К голосованию' }).click()
  await expect(battle(friend.page)).toContainText('Кто спел лучше?')
  await battle(friend.page)
    .getByRole('button', { name: /Кирилл/ })
    .click()
  await expect(battle(friend.page)).toContainText('Голос принят')
  await battle(page).getByRole('button', { name: 'Подвести итоги' }).click()
  await expect(battle(friend.page)).toContainText('Победитель — Кирилл!')
  await friend.ctx.close()
})

test('a song is pulled in by search with its lyrics', async ({ page }) => {
  test.skip(!process.env.UNISON_E2E_NETWORK, 'needs internet: set UNISON_E2E_NETWORK=1')
  test.setTimeout(300000)
  await create(page)
  await page.getByRole('button', { name: 'По ссылке или поиску' }).click()
  await page.getByLabel('Ссылка или название').fill('Кино Группа крови')
  await page.getByRole('button', { name: 'Найти' }).click()
  await page.locator('.import-results li button').first().click()
  await expect(page.getByRole('dialog')).toHaveCount(0, { timeout: 240000 })
  await expect(
    page.getByRole('region', { name: 'Текст песни' }).locator('li').first(),
  ).toBeVisible()
})
