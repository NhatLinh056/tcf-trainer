/** Lower case without accents, so "etudes" finds "études" and "do an" finds "đồ ăn". */
export function fold(text: string): string {
  return text.normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/[đĐ]/g, 'd').toLowerCase()
}
