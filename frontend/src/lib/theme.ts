import { useEffect, useState } from 'react'
import { flushSync } from 'react-dom'

export type Theme = 'light' | 'sepia' | 'dark'

export const THEME_KEY = 'tcf_theme'

export const THEME_COLORS: Record<Theme, string> = {
  light: '#22408f',
  sepia: '#5d3a2e',
  dark: '#131b33',
}

const listeners = new Set<(theme: Theme) => void>()

export function subscribeTheme(listener: (theme: Theme) => void): () => void {
  listeners.add(listener)
  return () => {
    listeners.delete(listener)
  }
}

export function getSavedTheme(): Theme {
  try {
    const raw = localStorage.getItem(THEME_KEY)
    if (raw === 'light' || raw === 'sepia' || raw === 'dark') return raw
  } catch {
    // Ignore storage failures in restricted browsing modes.
  }
  try {
    if (typeof window !== 'undefined' && window.matchMedia?.('(prefers-color-scheme: dark)').matches) {
      return 'dark'
    }
  } catch {
    // Ignore matchMedia failures in minimal test environments.
  }
  return 'light'
}

export function applyTheme(theme: Theme): void {
  document.documentElement.dataset.theme = theme
  const meta = document.querySelector<HTMLMetaElement>('meta[name="theme-color"]')
  if (meta) meta.content = THEME_COLORS[theme]
  try {
    localStorage.setItem(THEME_KEY, theme)
  } catch {
    // Ignore storage failures in restricted browsing modes.
  }
  for (const listener of listeners) listener(theme)
}

/** Swaps the notebook cover: the new theme slides over the old page where the browser can. */
function changeTheme(theme: Theme): void {
  const still = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
  if (still || theme === document.documentElement.dataset.theme || !document.startViewTransition) {
    applyTheme(theme)
    return
  }
  document.startViewTransition(() => flushSync(() => applyTheme(theme)))
}

export function useTheme(): [Theme, (next: Theme) => void] {
  const [theme, setTheme] = useState<Theme>(() => getSavedTheme())
  useEffect(() => subscribeTheme(setTheme), [])
  return [theme, changeTheme]
}
