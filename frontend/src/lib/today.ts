/** The learner's local calendar day as YYYY-MM-DD (sent with every activity). */
export function localDay(now: Date = new Date()): string {
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`
}

/** A day written the way French pupils head a page: "Mardi 29 décembre". */
export function frenchDate(day: string): string {
  const [y, m, d] = day.split('-').map(Number)
  const text = new Intl.DateTimeFormat('fr-FR', { weekday: 'long', day: 'numeric', month: 'long' })
    .format(new Date(y, m - 1, d))
  return text.charAt(0).toUpperCase() + text.slice(1)
}
