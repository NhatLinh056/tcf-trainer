import { MutationObserver, QueryObserver } from '@tanstack/react-query'
import { expect, it, vi } from 'vitest'
import { createQueryClient } from './queryClient'

it('refreshes the menu counts after every successful change', async () => {
  const client = createQueryClient()
  const counts = vi.fn(async () => ({ vocab: 1, mistakes: 0, bookmarks: 0 }))
  const stop = new QueryObserver(client, { queryKey: ['review-counts'], queryFn: counts }).subscribe(() => {})
  await vi.waitFor(() => expect(counts).toHaveBeenCalledTimes(1))
  await new MutationObserver(client, { mutationFn: async () => 'saved' }).mutate()
  await vi.waitFor(() => expect(counts).toHaveBeenCalledTimes(2))
  stop()
})
