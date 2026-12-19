import { type FormEvent, useState } from 'react'
import type { VocabEntry } from '../api/types'
import { sameWord, speak } from '../lib/french'

/** Hear the word, type it. A wrong spelling counts as "forgotten". */
export default function ListenType({ entry, onResult }: { entry: VocabEntry; onResult: (correct: boolean) => void }) {
  const [typed, setTyped] = useState('')
  const [checked, setChecked] = useState<boolean | null>(null)

  function check(event: FormEvent) {
    event.preventDefault()
    if (checked === null && typed.trim()) setChecked(sameWord(typed, entry.fr))
  }

  return (
    <article className="card">
      <form onSubmit={check}>
        <div className="actions" style={{ marginTop: 0 }}>
          <button type="button" className="secondary" onClick={() => speak(entry.fr, entry.audio_url)}>Nghe từ</button>
        </div>
        <div className="field" style={{ marginTop: 16 }}>
          <label htmlFor="listen-type">Từ bạn nghe được</label>
          <input id="listen-type" className="fr" value={typed} lang="fr" autoComplete="off" spellCheck={false}
            onChange={(e) => setTyped(e.target.value)} readOnly={checked !== null} autoFocus />
        </div>
        {checked === null && <button type="submit" disabled={!typed.trim()}>Kiểm tra</button>}
      </form>
      {checked !== null && (
        <div className={`feedback ${checked ? 'ok' : 'bad'}`}>
          <h3>{checked ? 'Đúng rồi' : 'Chưa đúng'}</h3>
          <p><span className="fr">{entry.fr}</span>: {entry.vi}</p>
          <div className="actions">
            <button type="button" onClick={() => onResult(checked)} autoFocus>Tiếp</button>
          </div>
        </div>
      )}
    </article>
  )
}
