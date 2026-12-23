import { useQuery } from '@tanstack/react-query'
import { type FormEvent, useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { api, unwrap } from '../api/client'
import AccentKeyboard from '../components/AccentKeyboard'
import { IconCheckCircle, IconRepeat } from '../components/Icons'
import PageSkeleton from '../components/Skeleton'
import { normalizeFr, speak } from '../lib/french'
import { insertAtCursor } from '../lib/insertAtCursor'

const TENSES = [
  { id: '', label: 'Tất cả thì' },
  { id: 'present', label: 'Présent' },
  { id: 'imparfait', label: 'Imparfait' },
  { id: 'passe_compose', label: 'Passé composé' },
  { id: 'plus_que_parfait', label: 'Plus-que-parfait' },
  { id: 'futur', label: 'Futur simple' },
  { id: 'conditionnel', label: 'Conditionnel' },
  { id: 'subjonctif', label: 'Subjonctif' },
  { id: 'imperatif', label: 'Impératif' },
] as const

const LEVELS = [
  { id: '', label: 'Mọi cấp độ' },
  { id: 'A2', label: 'A2' },
  { id: 'B1', label: 'B1' },
  { id: 'B2', label: 'B2' },
] as const

type DrillItem = Awaited<ReturnType<typeof fetchDrills>>[number]

function fetchDrills(tense: string, level: string, verb: string) {
  return unwrap(api.GET('/api/practice/conjugation', {
    params: {
      query: {
        count: 10,
        ...(tense ? { tense: tense as 'present' } : {}),
        ...(level ? { level: level as 'A2' } : {}),
        ...(verb ? { verb } : {}),
      },
    },
  }))
}

export default function Conjugation() {
  const [params, setParams] = useSearchParams()
  const verbParam = params.get('verb') ?? ''
  const [tense, setTense] = useState('')
  const [level, setLevel] = useState('')
  const [round, setRound] = useState(0)
  const [index, setIndex] = useState(0)
  const [score, setScore] = useState(0)
  const [retryQueue, setRetryQueue] = useState<DrillItem[] | null>(null)
  const [wrongDrills, setWrongDrills] = useState<DrillItem[]>([])
  const [typed, setTyped] = useState('')
  const [checked, setChecked] = useState<boolean | null>(null)
  const inputRef = useRef<HTMLInputElement>(null)

  const drills = useQuery({
    queryKey: ['conjugation', tense, level, verbParam, round],
    queryFn: () => fetchDrills(tense, level, verbParam),
    staleTime: Infinity,
  })

  function reset(nextTense = tense, nextLevel = level) {
    setTense(nextTense)
    setLevel(nextLevel)
    setRetryQueue(null)
    setWrongDrills([])
    setIndex(0)
    setScore(0)
    setTyped('')
    setChecked(null)
    setRound((r) => r + 1)
  }

  function retryMissed() {
    setRetryQueue(wrongDrills)
    setWrongDrills([])
    setIndex(0)
    setScore(0)
    setTyped('')
    setChecked(null)
  }

  function insert(char: string) {
    if (checked !== null) return
    const el = inputRef.current
    const start = el?.selectionStart ?? typed.length
    const end = el?.selectionEnd ?? typed.length
    const next = insertAtCursor(typed, start, end, char)
    setTyped(next.value)
    requestAnimationFrame(() => {
      el?.focus()
      el?.setSelectionRange(next.caret, next.caret)
    })
  }

  const list = retryQueue ?? drills.data ?? []
  const current = list[index]
  const finished = list.length > 0 && index >= list.length
  const pct = list.length > 0 ? Math.round((score / list.length) * 100) : 0

  function onSubmit(e: FormEvent) {
    e.preventDefault()
    if (!current) return
    if (checked !== null) {
      setIndex((i) => i + 1)
      setTyped('')
      setChecked(null)
      return
    }
    if (!typed.trim()) return
    const ok = current.accepted.some((a) => normalizeFr(a) === normalizeFr(typed))
    setChecked(ok)
    if (ok) setScore((s) => s + 1)
    else setWrongDrills((prev) => [...prev, current])
  }

  function fullPhrase(pronoun: string, answer: string): string {
    if (pronoun.startsWith('(')) return answer
    return pronoun.endsWith("'") ? `${pronoun}${answer}` : `${pronoun} ${answer}`
  }

  return (
    <>
      <h1>Chia động từ</h1>
      <p className="page-intro">
        Luyện nhanh 33 động từ tần suất cao trong TCF (gồm 5 động từ phản thân) qua 8 thì trọng tâm.{' '}
        <Link to="/knowledge?tab=verbs">Xem bảng chia tra cứu →</Link>
      </p>
      {verbParam && (
        <div className="refresher-banner">
          <span>Đang luyện riêng động từ <strong className="fr">{verbParam}</strong></span>
          <button
            type="button"
            className="secondary small"
            onClick={() => {
              setParams({}, { replace: true })
              reset(tense, level)
            }}
          >
            Luyện tất cả động từ
          </button>
        </div>
      )}
      <div className="filters">
        <select aria-label="Thì" value={tense} onChange={(e) => reset(e.target.value, level)}>
          {TENSES.map((t) => <option key={t.id} value={t.id}>{t.label}</option>)}
        </select>
        <select aria-label="Cấp độ" value={level} onChange={(e) => reset(tense, e.target.value)}>
          {LEVELS.map((l) => <option key={l.id} value={l.id}>{l.label}</option>)}
        </select>
      </div>

      {retryQueue === null && drills.isPending && <PageSkeleton lines={4} />}
      {retryQueue === null && drills.error && <p role="alert" className="error">{drills.error.message}</p>}

      {finished && (
        <section className="done-box summary-card">
          <h2 className="feedback-title">
            <IconCheckCircle size={20} className="task-done-icon" />
            <span>Hoàn thành: {score}/{list.length} câu đúng</span>
          </h2>
          <div className="summary-score">
            <div className="today-overall-meta">
              <span>Độ chính xác lượt này</span>
              <strong className="num">{pct}%</strong>
            </div>
            <span className="meter" aria-hidden="true">
              <span style={{ width: `${pct}%` }} />
            </span>
          </div>
          <div className="actions">
            {wrongDrills.length > 0 && (
              <button type="button" className="secondary button-icon" onClick={retryMissed}>
                <IconRepeat size={15} />
                <span>Làm lại {wrongDrills.length} câu vừa sai</span>
              </button>
            )}
            <button type="button" onClick={() => reset()}>Bộ mới (10 câu)</button>
          </div>
        </section>
      )}

      {current && !finished && (
        <article className="card">
          <div className="toolbar">
            <span className="counter">Câu {index + 1} / {list.length}</span>
            <span className="level-tag">{current.level}</span>
          </div>
          <span className="session-progress" aria-hidden="true">
            <span style={{ width: `${Math.min(100, (index / list.length) * 100)}%` }} />
          </span>
          <p className="conj-verb">
            <strong className="fr">{current.verb}</strong>{' '}
            <span className="muted">({current.meaning_vi})</span>
          </p>
          <p className="hint mt-0">{current.tense_label}</p>
          <form onSubmit={onSubmit}>
            <div className="conj-prompt">
              <label htmlFor="conj-input" className="fr">{current.pronoun}</label>
              <input
                ref={inputRef}
                id="conj-input"
                className="fr"
                value={typed}
                lang="fr"
                autoComplete="off"
                spellCheck={false}
                readOnly={checked !== null}
                onChange={(e) => setTyped(e.target.value)}
                autoFocus
              />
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
              <p className="answer fr">
                {fullPhrase(current.pronoun, current.answer)}
                {current.ipa && <span className="ipa"> /{current.ipa}/</span>}
              </p>
              <p className="hint">{current.hint_vi}</p>
              <div className="actions">
                <button
                  type="button"
                  className="secondary"
                  onClick={() => speak(fullPhrase(current.pronoun, current.answer))}
                >
                  Nghe
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setIndex((i) => i + 1)
                    setTyped('')
                    setChecked(null)
                  }}
                  autoFocus
                >
                  Câu tiếp
                </button>
              </div>
            </div>
          )}
        </article>
      )}
    </>
  )
}
