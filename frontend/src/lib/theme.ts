import { useEffect, useState } from 'react'

export type Theme = 'light' | 'sepia' | 'dark'

export const THEME_KEY = 'tcf_theme'

export const THEME_COLORS: Record<Theme, string> = {
  light: '#f6f8fc',
  sepia: '#f7f1e3',
  dark: '#0f1420',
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

export function useTheme(): [Theme, (next: Theme) => void] {
  const [theme, setTheme] = useState<Theme>(() => getSavedTheme())
  useEffect(() => subscribeTheme(setTheme), [])
  return [theme, applyTheme]
}
