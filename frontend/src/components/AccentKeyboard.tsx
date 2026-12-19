import { useState } from 'react'

const KEYS = ['é', 'è', 'ê', 'ë', 'à', 'â', 'ç', 'ù', 'û', 'ü', 'î', 'ï', 'ô', 'œ', 'æ', '«', '»']

/** Buttons for French characters missing from most laptop keyboards. Keeps focus in the text box. */
export default function AccentKeyboard({ onInsert }: { onInsert: (char: string) => void }) {
  const [upper, setUpper] = useState(false)
  return (
    <div className="accents" role="group" aria-label="Gõ chữ có dấu">
      {KEYS.map((key) => {
        const char = upper ? key.toLocaleUpperCase('fr') : key
        return (
          <button key={key} type="button" className="key" onMouseDown={(e) => e.preventDefault()}
            onClick={() => onInsert(char)}>
            {char}
          </button>
        )
      })}
      <button type="button" className={`key wide${upper ? ' on' : ''}`} aria-pressed={upper}
        onMouseDown={(e) => e.preventDefault()} onClick={() => setUpper((u) => !u)}>
        Chữ hoa
      </button>
    </div>
  )
}
