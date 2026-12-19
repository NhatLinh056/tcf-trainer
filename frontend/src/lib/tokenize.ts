export interface Token {
  text: string
  word: boolean
}

const WORD = /[\p{L}\p{N}][\p{L}\p{M}\p{N}'’ʼ-]*/gu

/** Split text into words (apostrophes and hyphens stay inside) and the text between them. */
export function tokenize(text: string): Token[] {
  const tokens: Token[] = []
  let last = 0
  for (const match of text.matchAll(WORD)) {
    const start = match.index ?? 0
    if (start > last) tokens.push({ text: text.slice(last, start), word: false })
    tokens.push({ text: match[0], word: true })
    last = start + match[0].length
  }
  if (last < text.length) tokens.push({ text: text.slice(last), word: false })
  return tokens
}
