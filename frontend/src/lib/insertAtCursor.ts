/** Insert text over the selection [selStart, selEnd) and return the new value and caret. */
export function insertAtCursor(
  value: string, selStart: number, selEnd: number, insert: string,
): { value: string; caret: number } {
  return {
    value: value.slice(0, selStart) + insert + value.slice(selEnd),
    caret: selStart + insert.length,
  }
}
