import html from '../../index.html?raw'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { applyTheme, getSavedTheme, subscribeTheme, THEME_COLORS, THEME_KEY } from './theme'

describe('theme helpers', () => {
  beforeEach(() => {
    localStorage.clear()
    delete document.documentElement.dataset.theme
    document.head.innerHTML = '<meta name="theme-color" content="#ffffff" />'
    vi.restoreAllMocks()
  })

  it('falls back to prefers-color-scheme dark when no saved preference exists', () => {
    vi.stubGlobal('matchMedia', vi.fn().mockReturnValue({ matches: true }))
    expect(getSavedTheme()).toBe('dark')
    localStorage.setItem(THEME_KEY, 'sepia')
    expect(getSavedTheme()).toBe('sepia')
  })

  it('updates dataset, theme-color meta, localStorage, and notifies subscribers', () => {
    const listener = vi.fn()
    const unsubscribe = subscribeTheme(listener)
    applyTheme('dark')
    expect(document.documentElement.dataset.theme).toBe('dark')
    expect(document.querySelector('meta[name="theme-color"]')?.getAttribute('content')).toBe(THEME_COLORS.dark)
    expect(localStorage.getItem(THEME_KEY)).toBe('dark')
    expect(listener).toHaveBeenCalledWith('dark')
    unsubscribe()
    applyTheme('light')
    expect(listener).toHaveBeenCalledTimes(1)
  })

  it('keeps the browser bar the same colour in the boot script', () => {
    for (const [theme, color] of Object.entries(THEME_COLORS)) {
      expect(html).toContain(`${theme}: '${color}'`)
    }
  })
})
