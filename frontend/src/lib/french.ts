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
