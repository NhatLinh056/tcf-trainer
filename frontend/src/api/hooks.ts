import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { localDay } from '../lib/today'
import { api, unwrap } from './client'
import type { ProfileIn, StatsSummary, Today } from './types'

export function useProfile() {
  return useQuery({ queryKey: ['profile'], queryFn: () => unwrap(api.GET('/api/profile')) })
}

export function useSaveProfile() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (body: ProfileIn) => unwrap(api.PUT('/api/profile', { body })),
    onSuccess: (profile) => {
      qc.setQueryData(['profile'], profile)
      for (const key of ['today', 'path', 'stats']) void qc.invalidateQueries({ queryKey: [key] })
    },
  })
}

export function useToday() {
  const day = localDay()
  return useQuery({
    queryKey: ['today', day],
    queryFn: async () =>
      (await unwrap(api.GET('/api/today', { params: { query: { day } } }))) as unknown as Today,
  })
}

export function useStats() {
  const day = localDay()
  return useQuery({
    queryKey: ['stats', day],
    queryFn: async () =>
      (await unwrap(
        api.GET('/api/stats/summary', { params: { query: { day } } }),
      )) as unknown as StatsSummary,
  })
}

export function usePath() {
  const day = localDay()
  return useQuery({
    queryKey: ['path', day],
    queryFn: () => unwrap(api.GET('/api/path', { params: { query: { day } } })),
    retry: false,
  })
}
