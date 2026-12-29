const MODIFIERS = new Set(['Shift', 'Control', 'Alt', 'Meta'])

/** Records whether the last action came from the keyboard, as `data-input` on <html>.
 *  Someone answering with 1-4 and Enter goes fast, so index.css skips repeated motion for them. */
export function trackInputMode(): void {
  const root = document.documentElement
  window.addEventListener('keydown', (e) => {
    if (!MODIFIERS.has(e.key)) root.dataset.input = 'keyboard'
  }, true)
  window.addEventListener('pointerdown', () => { root.dataset.input = 'pointer' }, true)
}
