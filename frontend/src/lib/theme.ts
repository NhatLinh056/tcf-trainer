export type Theme = 'light' | 'sepia' | 'dark'

export const THEME_KEY = 'tcf_theme'

export function getSavedTheme(): Theme {
  try {
    const raw = localStorage.getItem(THEME_KEY)
    return raw === 'sepia' || raw === 'dark' ? raw : 'light'
  } catch {
    return 'light'
  }
}

export function applyTheme(theme: Theme): void {
  document.documentElement.dataset.theme = theme
  try {
    localStorage.setItem(THEME_KEY, theme)
  } catch {
    // Ignore storage failures in restricted browsing modes.
  }
}
