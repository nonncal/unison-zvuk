import { test, expect, type Page } from '@playwright/test'
import { create, select, uploaded } from './api-support'
test.beforeEach(async ({ request }) =>
  expect((await request.get('/health/ready')).status()).toBe(200),
)
const panel = (page: Page) => page.getByRole('region', { name: 'Текст песни' })
test('an uploaded song takes an .lrc file, and lyrics can be replaced and removed', async ({
  page,
}) => {
  await create(page)
  await page.getByRole('button', { name: 'Загрузить файл' }).click()
  await page.getByLabel('Файл с текстом песни').setInputFiles({
    name: 'demo.lrc',
    mimeType: 'text/plain',
    buffer: Buffer.from('[00:01.00]Первая строка\n[00:03.00]Вторая строка\n', 'utf-8'),
  })
  await page.getByLabel('Выберите аудиофайл').setInputFiles('tests/fixtures/demo-1.wav')
  await uploaded(page)
  await select(page, 'demo-1')
  await expect(panel(page).locator('li')).toHaveCount(2)
  await expect(panel(page)).toContainText('Первая строка')
  await panel(page).getByRole('button', { name: 'Изменить текст' }).click()
  await page.getByLabel('Или вставьте текст').fill('Просто текст\nбез таймкодов')
  await page.getByRole('button', { name: 'Сохранить текст' }).click()
  await expect(panel(page)).toContainText('Текст без таймкодов')
  await expect(panel(page)).toContainText('Просто текст')
  await panel(page).getByRole('button', { name: 'Изменить текст' }).click()
  await page.getByRole('button', { name: 'Убрать текст' }).click()
  await expect(panel(page)).toContainText('У этой песни нет текста')
})
test('lyrics stored inside an uploaded file are picked up by the worker', async ({ page }) => {
  await create(page)
  await page.getByRole('button', { name: 'Загрузить файл' }).click()
  await page.getByLabel('Выберите аудиофайл').setInputFiles('tests/fixtures/tone-with-lyrics.mp3')
  await uploaded(page)
  await select(page, 'Tone with lyrics')
  await expect(panel(page)).toContainText('Текст из тегов файла')
  await expect(panel(page).locator('li')).toHaveCount(3)
})

test('a lyrics file picked while the audio is still uploading is applied', async ({ page }) => {
  await create(page)
  await page.getByRole('button', { name: 'Загрузить файл' }).click()
  await page.getByLabel('Выберите аудиофайл').setInputFiles('tests/fixtures/demo-1.wav')
  await page.getByLabel('Файл с текстом песни').setInputFiles({
    name: 'late.lrc',
    mimeType: 'text/plain',
    buffer: Buffer.from('[00:01.00]Поздняя строка\n[00:03.00]Ещё одна\n', 'utf-8'),
  })
  // The dialog closes on its own and the song becomes current with the lyrics attached.
  await uploaded(page)
  await expect(page.getByRole('heading', { name: 'demo-1', exact: true })).toBeVisible()
  await expect(panel(page)).toContainText('Поздняя строка')
})
