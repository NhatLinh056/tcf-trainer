const APOSTROPHES = /[’ʼ‘`]/g
const ARTICLE = /^(?:le |la |les |l'|un |une |des )/

/** Same rule as the backend: NFC, straight apostrophes, single spaces, lowercase. */
export function normalizeFr(text: string): string {
  return text.normalize('NFC').replace(APOSTROPHES, "'").replace(/\s+/g, ' ').trim().toLowerCase()
}

/** True when two French words match, with or without a leading article. */
export function sameWord(a: string, b: string): boolean {
  const x = normalizeFr(a)
  const y = normalizeFr(b)
  return x === y || x.replace(ARTICLE, '') === y.replace(ARTICLE, '')
}

const VERB_TAGS: Record<string, string> = {
  'ind:pre': 'hiện tại',
  'ind:imp': 'imparfait',
  'ind:fut': 'tương lai',
  'ind:pas': 'passé simple',
  'cnd:pre': 'điều kiện',
  'sub:pre': 'subjonctif',
  'sub:imp': 'subjonctif imp.',
  'imp:pre': 'mệnh lệnh',
  'par:pas': 'quá khứ phân từ',
  'par:pre': 'hiện tại phân từ',
  inf: 'nguyên mẫu',
}

/** Translate Lexique verb_info tags into up to two compact Vietnamese hints. */
export function formatVerbInfo(raw?: string | null): string | null {
  if (!raw) return null
  const labels: string[] = []
  for (const part of raw.split(/[,;]/)) {
    const trimmed = part.trim().toLowerCase()
    if (!trimmed) continue
    const key = trimmed.startsWith('inf') ? 'inf' : trimmed.split(':').slice(0, 2).join(':')
    const label = VERB_TAGS[key]
    if (label && !labels.includes(label)) labels.push(label)
    if (labels.length === 2) break
  }
  return labels.length > 0 ? labels.join(' / ') : null
}

/** Play the entry's generated audio, or fall back to the browser's French voice. */
export function speak(text: string, audioUrl?: string | null): void {
  if (audioUrl) {
    void new Audio(audioUrl).play()
    return
  }
  if (!('speechSynthesis' in window)) return
  const utterance = new SpeechSynthesisUtterance(text)
  utterance.lang = 'fr-FR'
  const voice = window.speechSynthesis.getVoices().find((v) => v.lang.startsWith('fr'))
  if (voice) utterance.voice = voice
  window.speechSynthesis.cancel()
  window.speechSynthesis.speak(utterance)
}
