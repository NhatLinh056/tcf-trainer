import createClient from 'openapi-fetch'
import type { paths } from './schema'

export const api = createClient<paths>({
  baseUrl: window.location.origin,
  // Resolve fetch at call time so tests can replace it.
  fetch: (request) => globalThis.fetch(request),
})

export class ApiError extends Error {}

type Result<T> = { data?: T; error?: unknown; response: Response }

/** Return the data of an openapi-fetch call or throw an ApiError with the server's message. */
export async function unwrap<T>(call: Promise<Result<T>>): Promise<T> {
  const { data, error, response } = await call
  if (error !== undefined || data === undefined) {
    const detail = (error as { detail?: unknown } | undefined)?.detail
    const message = typeof detail === 'string' ? detail : `Lỗi máy chủ (${response.status})`
    throw new ApiError(message)
  }
  return data
}
