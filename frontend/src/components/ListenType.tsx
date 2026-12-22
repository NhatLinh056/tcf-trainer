import { type FormEvent, useRef, useState } from 'react'
import type { VocabEntry } from '../api/types'
import { useCtrlTap } from '../lib/ctrlTap'
import { sameWord, speak } from '../lib/french'
import { insertAtCursor } from '../lib/insertAtCursor'
import AccentKeyboard from './AccentKeyboard'

/** Hear the word, type it. A wrong spelling counts as "forgotten". */
export default function ListenType({ entry, onResult }: { entry: VocabEntry; onResult: (correct: boolean) => void }) {
  const input = useRef<HTMLInputElement>(null)
  const [typed, setTyped] = useState('')
  const [checked, setChecked] = useState<boolean | null>(null)
  const primaryAudio = entry.human_audio?.url ?? entry.audio_url
  const hasBothVoices = Boolean(entry.human_audio?.url && entry.audio_url)

  useCtrlTap(() => speak(entry.fr, primaryAudio))

  function insert(char: string) {
    if (checked !== null) return
    const el = input.current
    const start = el?.selectionStart ?? typed.length
    const end = el?.selectionEnd ?? typed.length
    const next = insertAtCursor(typed, start, end, char)
    setTyped(next.value)
    requestAnimationFrame(() => {
      el?.focus()
      el?.setSelectionRange(next.caret, next.caret)
    })
  }

  function check(event: FormEvent) {
    event.preventDefault()
    if (checked === null && typed.trim()) setChecked(sameWord(typed, entry.fr))
  }

  return (
    <article className="card">
      <form onSubmit={check}>
        <div className="actions" style={{ marginTop: 0 }}>
          <button type="button" className="secondary" onClick={() => speak(entry.fr, primaryAudio)}>Nghe từ</button>
          {hasBothVoices && (
            <button type="button" className="secondary" onClick={() => speak(entry.fr, entry.audio_url)}>
              Giọng máy
            </button>
          )}
          <span className="hint">Ctrl: nghe lại</span>
        </div>
        <div className="field" style={{ marginTop: 16 }}>
          <label htmlFor="listen-type">Từ bạn nghe được</label>
          <input ref={input} id="listen-type" className="fr" value={typed} lang="fr" autoComplete="off" spellCheck={false}
            onChange={(e) => setTyped(e.target.value)} readOnly={checked !== null} autoFocus />
        </div>
        {checked === null && <AccentKeyboard onInsert={insert} />}
        {checked === null && (
          <div className="actions">
            <button type="submit" disabled={!typed.trim()}>Kiểm tra</button>
          </div>
        )}
      </form>
      {checked !== null && (
        <div className={`feedback ${checked ? 'ok' : 'bad'}`}>
          <h3>{checked ? 'Đúng rồi' : 'Chưa đúng'}</h3>
          <p>
            <span className="fr">{entry.fr}</span>
            {entry.ipa && <span className="ipa"> /{entry.ipa}/</span>}: {entry.vi}
          </p>
          <div className="actions">
            <button type="button" onClick={() => onResult(checked)} autoFocus>Tiếp</button>
          </div>
        </div>
      )}
    </article>
  )
}
