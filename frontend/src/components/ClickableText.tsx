import { useState } from 'react'
import { tokenize } from '../lib/tokenize'
import WordPopover from './WordPopover'

/** French text where every word can be clicked to see its meaning. */
export default function ClickableText({ text }: { text: string }) {
  const [open, setOpen] = useState<{ word: string; index: number } | null>(null)
  const tokens = tokenize(text)

  return (
    <div className="fr reading-text">
      {tokens.map((token, index) =>
        token.word ? (
          <span key={index} className="word-wrap">
            <button
              type="button"
              className={`word${open?.index === index ? ' open' : ''}`}
              onClick={() => setOpen(open?.index === index ? null : { word: token.text, index })}
            >
              {token.text}
            </button>
            {open?.index === index && <WordPopover word={token.text} onClose={() => setOpen(null)} />}
          </span>
        ) : (
          <span key={index}>{token.text}</span>
        ),
      )}
    </div>
  )
}
