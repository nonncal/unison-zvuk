import { beforeEach, describe, expect, it } from 'vitest'
import { ratePrompt } from './prompt-store'
const never = () => false
function current() {
  // usePromptTrack reads the same snapshot; observe it through a subscription-free probe.
  let value: string | null = null
  ratePrompt.peek((id) => (value = id))
  return value
}
describe('ratePrompt', () => {
  beforeEach(() => ratePrompt.reset())
  it('asks about a track that ended after playing', () => {
    ratePrompt.observe('a', 'playing', never)
    ratePrompt.observe('a', 'ended', never)
    expect(current()).toBe('a')
  })
  it('asks about the previous track when another one replaces it', () => {
    ratePrompt.observe('a', 'playing', never)
    ratePrompt.observe('b', 'paused', never)
    expect(current()).toBe('a')
  })
  it('asks even when the next track is already playing in the same update', () => {
    ratePrompt.observe('a', 'playing', never)
    ratePrompt.observe('b', 'playing', never)
    expect(current()).toBe('a')
  })
  it('stays silent for tracks never heard, closed ones and already rated ones', () => {
    ratePrompt.observe('c', 'paused', never)
    ratePrompt.observe('d', 'paused', never)
    expect(current()).toBeNull()
    ratePrompt.observe('d', 'playing', never)
    ratePrompt.observe('d', 'ended', (id) => id === 'd')
    expect(current()).toBeNull()
    ratePrompt.observe('e', 'playing', never)
    ratePrompt.observe('f', 'paused', never)
    ratePrompt.close('e')
    expect(current()).toBeNull()
  })
})
