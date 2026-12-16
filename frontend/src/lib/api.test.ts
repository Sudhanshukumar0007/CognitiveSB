import { afterEach, expect, it, vi } from 'vitest'
import { waitForTaskResult } from './api'

vi.mock('./supabase', () => ({
  supabase: { auth: { getSession: async () => ({ data: { session: { access_token: 'test' } } }) } },
}))

afterEach(() => {
  vi.unstubAllGlobals()
  vi.useRealTimers()
})

it('polls with the session token and returns the worker result', async () => {
  const fetch = vi.fn().mockResolvedValue(Response.json({ state: 'success', result: { ready: true } }))
  vi.stubGlobal('fetch', fetch)
  expect(await waitForTaskResult('abc')).toEqual({ ready: true })
  expect(fetch).toHaveBeenCalledWith(expect.stringMatching(/\/task\/abc$/),
    expect.objectContaining({ headers: { Authorization: 'Bearer test' } }))
})

it('stops polling when the view closes during backoff', async () => {
  vi.useFakeTimers()
  const fetch = vi.fn().mockResolvedValue(Response.json({ state: 'started' }))
  vi.stubGlobal('fetch', fetch)
  const controller = new AbortController()
  const result = waitForTaskResult('abc', { signal: controller.signal })
  await vi.advanceTimersByTimeAsync(1)
  controller.abort()
  await expect(result).rejects.toMatchObject({ name: 'AbortError' })
  await vi.advanceTimersByTimeAsync(5000)
  expect(fetch).toHaveBeenCalledTimes(1)
})
