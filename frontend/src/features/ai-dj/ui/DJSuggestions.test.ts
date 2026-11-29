import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import type { HTTPModels } from '@/shared/api'
import { DJSuggestions, DJStatus } from './DJSuggestions'

const result: HTTPModels['DJResult'] = {
  reply: 'Вот две песни для тихого вечера.',
  suggestions: [
    {
      kind: 'roomTrack',
      trackId: 'id',
      title: 'Ноктюрн',
      artist: 'Шопен',
      reason: 'Тихое фортепиано',
    },
    { kind: 'external', title: 'Clair de Lune', artist: 'Дебюсси', reason: 'Похожее настроение' },
  ],
}

describe('ИИ-диджей', () => {
  it('shows room and external suggestions with the appropriate actions', () => {
    const markup = renderToStaticMarkup(
      createElement(DJSuggestions, {
        result,
        queued: [],
        canEdit: true,
        disabled: false,
        onAdd: () => undefined,
        onImport: () => undefined,
      }),
    )
    expect(markup).toContain('Ноктюрн')
    expect(markup).toContain('В очередь')
    expect(markup).toContain('Clair de Lune')
    expect(markup).toMatch(/<button class="button button-secondary">Найти и добавить/)
  })

  it('offers a proposal to a listener and marks queued tracks', () => {
    const render = (queued: string[]) =>
      renderToStaticMarkup(
        createElement(DJSuggestions, {
          result,
          queued,
          canEdit: false,
          disabled: false,
          onAdd: () => undefined,
          onImport: () => undefined,
        }),
      )
    expect(render([])).toContain('Предложить')
    expect(render([])).toMatch(/<button[^>]+disabled[^>]*>Найти и добавить/)
    expect(render(['id'])).toContain('Уже в очереди')
  })

  it('shows an accessible unavailable state', () => {
    const markup = renderToStaticMarkup(
      createElement(DJStatus, {
        loading: false,
        error: 'ИИ-диджей сейчас недоступен',
      }),
    )
    expect(markup).toContain('role="alert"')
    expect(markup).toContain('ИИ-диджей сейчас недоступен')
  })
})
