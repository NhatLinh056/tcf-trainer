import { MutationCache, QueryClient } from '@tanstack/react-query'

export function createQueryClient(): QueryClient {
  const client: QueryClient = new QueryClient({
    defaultOptions: { queries: { refetchOnWindowFocus: false, retry: 1 } },
    // Answers, card reviews and bookmarks all move the menu counts, wherever they happen.
    mutationCache: new MutationCache({
      onSuccess: () => void client.invalidateQueries({ queryKey: ['review-counts'] }),
    }),
  })
  return client
}
