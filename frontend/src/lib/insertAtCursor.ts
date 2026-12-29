import { flushSync } from 'react-dom'

/** Insert text over the selection [selStart, selEnd) and return the new value and caret. */
export function insertAtCursor(
  value: string, selStart: number, selEnd: number, insert: string,
): { value: string; caret: number } {
  return {
    value: value.slice(0, selStart) + insert + value.slice(selEnd),
    caret: selStart + insert.length,
  }
}

/** Type `char` into a controlled field for an on-screen key. The caret is placed before this
 *  returns: placing it a frame later scrambles letters typed in between. */
export function typeIntoField(
  el: HTMLInputElement | HTMLTextAreaElement | null | undefined,
  value: string, char: string, setValue: (value: string) => void,
): void {
  const next = insertAtCursor(value, el?.selectionStart ?? value.length, el?.selectionEnd ?? value.length, char)
  flushSync(() => setValue(next.value))
  el?.focus()
  el?.setSelectionRange(next.caret, next.caret)
}
