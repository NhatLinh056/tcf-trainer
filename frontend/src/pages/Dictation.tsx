import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef, useState } from 'react'
import { api, unwrap } from '../api/client'
import { useToday } from '../api/hooks'
import type { CheckResult, ClozeCheckResult } from '../api/types'
import AccentKeyboard from '../components/AccentKeyboard'
import AudioPlayer from '../components/AudioPlayer'
import ClickableText from '../components/ClickableText'
import DiffView from '../components/DiffView'
import { IconCheckCircle, IconRepeat } from '../components/Icons'
import MarksView from '../components/MarksView'
import PageSkeleton from '../components/Skeleton'
import { useCtrlTap } from '../lib/ctrlTap'
import { insertAtCursor } from '../lib/insertAtCursor'
import { licenceInfo } from '../lib/licence'
import { localDay } from '../lib/today'

type Mode = 'full' | 'cloze'

function ClozeExercise({
  dictationId,
  onBack,
  onModeChange,
}: {
  dictationId: string
  onBack: () => void
  onModeChange: (m: Mode) => void
}) {
  const qc = useQueryClient()
  const inputRefs = useRef<(HTMLInputElement | null)[]>([])
  const activeBlank = useRef(0)
  const resumed = useRef(false)
  const [day] = useState(localDay)
  const [index, setIndex] = useState(0)
  const [answers, setAnswers] = useState<string[]>([])
  const [result, setResult] = useState<ClozeCheckResult | null>(null)
  const [scores, setScores] = useState<number[]>([])
  const [showHint, setShowHint] = useState(false)
  const [replay, setReplay] = useState(0)
  useCtrlTap(() => setReplay((n) => n + 1))

  const detail = useQuery({
    queryKey: ['dictation', dictationId, day],
    queryFn: () => unwrap(api.GET('/api/dictations/{dictation_id}', {
      params: { path: { dictation_id: dictationId }, query: { day } },
    })),
  })

  useEffect(() => {
    if (!detail.data || resumed.current) return
    resumed.current = true
    const doneSet = new Set(detail.data.done_indices ?? [])
    let firstOpen = 0
    while (firstOpen < detail.data.sentence_count && doneSet.has(firstOpen)) {
      firstOpen += 1
    }
    if (firstOpen > 0 && firstOpen < detail.data.sentence_count) {
      setIndex(firstOpen)
    }
  }, [detail.data])

  const finished = Boolean(detail.data && index >= detail.data.sentence_count)
  const cloze = useQuery({
    queryKey: ['dictation-cloze', dictationId, index, showHint],
    queryFn: () => unwrap(api.GET('/api/dictations/{dictation_id}/sentences/{index}/cloze', {
      params: { path: { dictation_id: dictationId, index }, query: { hint: showHint } },
    })),
    enabled: Boolean(detail.data && !finished),
    placeholderData: keepPreviousData,
  })

  const blankCount = cloze.data?.blank_count ?? 0
  const currentAnswers = answers.length === blankCount ? answers : Array(blankCount).fill('')

  const check = useMutation({
    mutationFn: (reveal: boolean) => unwrap(api.POST('/api/dictations/{dictation_id}/sentences/{index}/cloze/check', {
      params: { path: { dictation_id: dictationId, index } },
      body: { answers: currentAnswers, day, reveal },
    })),
    onSuccess: (data) => {
      setResult(data)
      if (data.expected != null) {
        if (typeof data.accuracy === 'number') setScores((prev) => [...prev, data.accuracy ?? 0])
        void qc.invalidateQueries({ queryKey: ['today'] })
      }
    },
  })

  if (detail.isError) {
    return (
      <section>
        <p role="alert" className="error">{detail.error.message}</p>
        <button type="button" className="secondary" onClick={onBack}>Chọn bài khác</button>
      </section>
    )
  }
  if (!detail.data) return <PageSkeleton lines={4} />
  const d = detail.data
  const ended = result?.expected != null

  function setBlank(i: number, value: string) {
    setAnswers((prev) => {
      const next = prev.length === blankCount ? [...prev] : Array(blankCount).fill('')
      next[i] = value
      return next
    })
  }

  function insert(char: string) {
    if (ended) return
    const i = activeBlank.current
    const el = inputRefs.current[i]
    const current = currentAnswers[i] ?? ''
    const start = el?.selectionStart ?? current.length
    const end = el?.selectionEnd ?? current.length
    const next = insertAtCursor(current, start, end, char)
    setBlank(i, next.value)
    requestAnimationFrame(() => {
      el?.focus()
      el?.setSelectionRange(next.caret, next.caret)
    })
  }

  function submit() {
    if (check.isPending || ended || !blankCount) return
    check.mutate(false)
  }

  function nextSentence() {
    setIndex((i) => i + 1)
    setAnswers([])
    setResult(null)
    setShowHint(false)
    activeBlank.current = 0
  }

  function restartExercise() {
    setIndex(0)
    setAnswers([])
    setResult(null)
    setScores([])
    setShowHint(false)
    activeBlank.current = 0
  }

  if (finished) {
    const avgPct = scores.length > 0
      ? Math.round((scores.reduce((a, b) => a + b, 0) / scores.length) * 100)
      : null
    return (
      <section className="done-box summary-card">
        <h2 className="feedback-title">
          <IconCheckCircle size={20} className="task-done-icon" />
          <span>Xong bài «{d.title}»</span>
        </h2>
        {avgPct !== null && (
          <div className="summary-score">
            <div className="today-overall-meta">
              <span>Độ chính xác trung bình (lần kiểm tra đầu)</span>
              <strong className="num">{avgPct}%</strong>
            </div>
            <span className="meter" aria-hidden="true">
              <span style={{ width: `${avgPct}%` }} />
            </span>
          </div>
        )}
        <div className="actions">
          <button type="button" className="secondary button-icon" onClick={restartExercise}>
            <IconRepeat size={15} />
            <span>Làm lại bài này</span>
          </button>
          <button type="button" onClick={onBack}>Chọn bài khác</button>
        </div>
      </section>
    )
  }

  const byIndex = new Map((result?.results ?? []).map((r) => [r.index, r]))

  return (
    <section>
      <div className="format-bar" role="group" aria-label="Chế độ luyện nghe chép">
        <button type="button" className="chip" onClick={() => onModeChange('full')}>Chép toàn câu</button>
        <button type="button" className="chip active" onClick={() => onModeChange('cloze')}>Nghe điền khuyết</button>
      </div>
      <header className="page-head">
        <h2 className="fr">{d.title}</h2>
        <span className="counter">Câu {index + 1} / {d.sentence_count}</span>
      </header>
      <span className="session-progress" aria-hidden="true">
        <span style={{ width: `${Math.min(100, (index / d.sentence_count) * 100)}%` }} />
      </span>
      <AudioPlayer key={`${d.id}-${index}`} src={d.audio_urls[index]} mode="practice" replay={replay} />
      {d.speakers && d.speakers.length > 0 && (
        <p className="hint credit">
          Giọng đọc: {d.speakers.map((s) => `${s.author}, Tatoeba (${licenceInfo(s.licence).name})`).join('; ')}
        </p>
      )}

      {cloze.isPending && <p className="muted">Đang chuẩn bị chỗ trống…</p>}
      {cloze.error && <p role="alert" className="error">{cloze.error.message}</p>}
      {cloze.data && (
        <div className="cloze-sentence fr" aria-label="Câu điền khuyết">
          {cloze.data.parts.map((part, pIdx) => {
            if (part.kind === 'text') return <span key={pIdx}>{part.text}</span>
            const bIdx = part.index ?? 0
            const blankResult = byIndex.get(bIdx)
            const cls = !blankResult
              ? 'cloze-input'
              : blankResult.correct
                ? 'cloze-input ok'
                : 'cloze-input bad'
            const width = `${Math.max(6, (part.length ?? 6) + 2)}ch`
            return (
              <input
                key={`blank-${bIdx}`}
                ref={(el) => { inputRefs.current[bIdx] = el }}
                type="text"
                className={cls}
                style={{ width }}
                aria-label={`Chỗ trống ${bIdx + 1}`}
                lang="fr"
                autoComplete="off"
                spellCheck={false}
                readOnly={ended}
                placeholder={part.first_letter ? `${part.first_letter}…` : '…'}
                value={currentAnswers[bIdx] ?? ''}
                onFocus={() => { activeBlank.current = bIdx }}
                onChange={(e) => setBlank(bIdx, e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' && !e.shiftKey) {
                    e.preventDefault()
                    if (ended) nextSentence()
                    else submit()
                  }
                }}
              />
            )
          })}
        </div>
      )}

      <AccentKeyboard onInsert={insert} />

      {!ended && (
        <div className="actions">
          <button
            type="button"
            onClick={submit}
            disabled={!blankCount || check.isPending || currentAnswers.every((a) => !a.trim())}
          >
            Kiểm tra
          </button>
          {result && !showHint && (
            <button type="button" className="secondary" onClick={() => setShowHint(true)}>
              Gợi ý chữ đầu
            </button>
          )}
          {result && (
            <button type="button" className="secondary" disabled={check.isPending} onClick={() => check.mutate(true)}>
              Xem đáp án
            </button>
          )}
          <span className="hint">Ctrl: nghe lại. Enter: kiểm tra.</span>
        </div>
      )}
      {check.error && <p className="error">{check.error.message}</p>}

      {ended && (
        <section className={`feedback ${result.perfect ? 'ok' : 'bad'}`} aria-live="polite">
          <h3>
            {result.accuracy === 1
              ? 'Chính xác'
              : `${result.perfect ? 'Đã sửa đúng. Lần kiểm tra đầu đúng' : 'Lần kiểm tra đầu đúng'} ${Math.round((result.accuracy ?? 0) * 100)}%`}
          </h3>
          <ClickableText as="div" className="fr answer" text={result.expected ?? ''} />
          {result.added_entry_ids.length > 0 && (
            <p className="muted">Đã thêm {result.added_entry_ids.length} từ vào danh sách ôn tập.</p>
          )}
          <div className="actions">
            <button type="button" onClick={nextSentence} autoFocus>Câu tiếp</button>
          </div>
        </section>
      )}
    </section>
  )
}

function Exercise({
  dictationId,
  onBack,
  onModeChange,
}: {
  dictationId: string
  onBack: () => void
  onModeChange: (m: Mode) => void
}) {
  const qc = useQueryClient()
  const box = useRef<HTMLTextAreaElement>(null)
  const resumed = useRef(false)
  const [day] = useState(localDay)
  const [index, setIndex] = useState(0)
  const [typed, setTyped] = useState('')
  const [result, setResult] = useState<CheckResult | null>(null)
  const [scores, setScores] = useState<number[]>([])
  const [hint, setHint] = useState<string | null>(null)
  const [replay, setReplay] = useState(0)
  useCtrlTap(() => setReplay((n) => n + 1))

  const detail = useQuery({
    queryKey: ['dictation', dictationId, day],
    queryFn: () => unwrap(api.GET('/api/dictations/{dictation_id}', {
      params: { path: { dictation_id: dictationId }, query: { day } },
    })),
  })

  useEffect(() => {
    if (!detail.data || resumed.current) return
    resumed.current = true
    const doneSet = new Set(detail.data.done_indices ?? [])
    let firstOpen = 0
    while (firstOpen < detail.data.sentence_count && doneSet.has(firstOpen)) {
      firstOpen += 1
    }
    if (firstOpen > 0 && firstOpen < detail.data.sentence_count) {
      setIndex(firstOpen)
    }
  }, [detail.data])

  const path = { dictation_id: dictationId, index }
  const check = useMutation({
    mutationFn: (reveal: boolean) => unwrap(api.POST('/api/dictations/{dictation_id}/sentences/{index}/check', {
      params: { path }, body: { typed, day, reveal },
    })),
    onSuccess: (data) => {
      setResult(data)
      if (data.score) {
        setScores((prev) => [...prev, data.score!.accuracy])
        void qc.invalidateQueries({ queryKey: ['today'] })
      }
    },
  })
  const hintQuery = useMutation({
    mutationFn: () => unwrap(api.GET('/api/dictations/{dictation_id}/sentences/{index}/hint', { params: { path } })),
    onSuccess: (data) => setHint(data.hint),
  })

  if (detail.isError) {
    return (
      <section>
        <p role="alert" className="error">{detail.error.message}</p>
        <button type="button" className="secondary" onClick={onBack}>Chọn bài khác</button>
      </section>
    )
  }
  if (!detail.data) return <PageSkeleton lines={4} />
  const d = detail.data
  const finished = index >= d.sentence_count
  const ended = result?.expected != null

  function insert(char: string) {
    const el = box.current
    const start = el?.selectionStart ?? typed.length
    const end = el?.selectionEnd ?? typed.length
    const next = insertAtCursor(typed, start, end, char)
    setTyped(next.value)
    requestAnimationFrame(() => {
      el?.focus()
      el?.setSelectionRange(next.caret, next.caret)
    })
  }

  function submit() {
    if (!typed.trim() || check.isPending || ended) return
    check.mutate(false)
  }

  function nextSentence() {
    setIndex((i) => i + 1)
    setTyped('')
    setResult(null)
    setHint(null)
    requestAnimationFrame(() => box.current?.focus())
  }

  function restartExercise() {
    setIndex(0)
    setTyped('')
    setResult(null)
    setScores([])
    setHint(null)
    requestAnimationFrame(() => box.current?.focus())
  }

  if (finished) {
    const avgPct = scores.length > 0
      ? Math.round((scores.reduce((a, b) => a + b, 0) / scores.length) * 100)
      : null
    return (
      <section className="done-box summary-card">
        <h2 className="feedback-title">
          <IconCheckCircle size={20} className="task-done-icon" />
          <span>Xong bài «{d.title}»</span>
        </h2>
        {avgPct !== null && (
          <div className="summary-score">
            <div className="today-overall-meta">
              <span>Độ chính xác trung bình (lần kiểm tra đầu)</span>
              <strong className="num">{avgPct}%</strong>
            </div>
            <span className="meter" aria-hidden="true">
              <span style={{ width: `${avgPct}%` }} />
            </span>
          </div>
        )}
        <div className="actions">
          <button type="button" className="secondary button-icon" onClick={restartExercise}>
            <IconRepeat size={15} />
            <span>Làm lại bài này</span>
          </button>
          <button type="button" onClick={onBack}>Chọn bài khác</button>
        </div>
      </section>
    )
  }

  return (
    <section>
      <div className="format-bar" role="group" aria-label="Chế độ luyện nghe chép">
        <button type="button" className="chip active" onClick={() => onModeChange('full')}>Chép toàn câu</button>
        <button type="button" className="chip" onClick={() => onModeChange('cloze')}>Nghe điền khuyết</button>
      </div>
      <header className="page-head">
        <h2 className="fr">{d.title}</h2>
        <span className="counter">Câu {index + 1} / {d.sentence_count}</span>
      </header>
      <span className="session-progress" aria-hidden="true">
        <span style={{ width: `${Math.min(100, (index / d.sentence_count) * 100)}%` }} />
      </span>
      <AudioPlayer key={`${d.id}-${index}`} src={d.audio_urls[index]} mode="practice" replay={replay} />
      {d.speakers && d.speakers.length > 0 && (
        <p className="hint credit">
          Giọng đọc: {d.speakers.map((s) => `${s.author}, Tatoeba (${licenceInfo(s.licence).name})`).join('; ')}
        </p>
      )}

      <div className="seyes">
        <textarea
          ref={box}
          aria-label="Câu bạn nghe được"
          value={typed}
          onChange={(e) => setTyped(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
              e.preventDefault()
              if (ended) nextSentence()
              else submit()
            }
          }}
          spellCheck={false}
          autoCapitalize="off"
          autoComplete="off"
          lang="fr"
          rows={3}
          readOnly={ended}
          placeholder="Gõ câu bạn nghe được…"
        />
      </div>
      <AccentKeyboard onInsert={insert} />
      {hint && <p className="hint-line fr" aria-label="Gợi ý">{hint}</p>}

      {!ended && (
        <>
          {result && <MarksView marks={result.marks} />}
          <div className="actions">
            <button type="button" onClick={submit} disabled={!typed.trim() || check.isPending}>
              Kiểm tra
            </button>
            {result && !hint && (
              <button type="button" className="secondary" disabled={hintQuery.isPending} onClick={() => hintQuery.mutate()}>
                Gợi ý chữ đầu
              </button>
            )}
            {result && (
              <button type="button" className="secondary" disabled={check.isPending} onClick={() => check.mutate(true)}>
                Xem đáp án
              </button>
            )}
            <span className="hint">Ctrl: nghe lại. Enter: kiểm tra. Sửa từ sai rồi kiểm tra tiếp.</span>
          </div>
        </>
      )}
      {hintQuery.error && <p className="error">{hintQuery.error.message}</p>}
      {check.error && <p className="error">{check.error.message}</p>}

      {ended && result.score && (
        <section className={`feedback ${result.perfect ? 'ok' : 'bad'}`} aria-live="polite">
          <h3>
            {result.score.accuracy === 1
              ? 'Chính xác'
              : `${result.perfect ? 'Đã sửa đúng. Lần kiểm tra đầu đúng' : 'Lần kiểm tra đầu đúng'} ${Math.round(result.score.accuracy * 100)}%`}
          </h3>
          <ClickableText as="div" className="fr answer" text={result.expected ?? ''} />
          {result.score.accuracy < 1 && <DiffView tokens={result.score.tokens} />}
          {result.added_entry_ids.length > 0 && (
            <p className="muted">Đã thêm {result.added_entry_ids.length} từ vào danh sách ôn tập.</p>
          )}
          <div className="actions">
            <button type="button" onClick={nextSentence} autoFocus>Câu tiếp</button>
          </div>
        </section>
      )}
    </section>
  )
}

export default function Dictation() {
  const today = useToday()
  const all = useQuery({ queryKey: ['dictations'], queryFn: () => unwrap(api.GET('/api/dictations')) })
  const [current, setCurrent] = useState<string | null>(null)
  const [mode, setMode] = useState<Mode>('full')
  const [levelFilter, setLevelFilter] = useState<string>('')

  if (current) {
    return (
      <>
        <h1>{mode === 'cloze' ? 'Nghe điền khuyết' : 'Chép chính tả'}</h1>
        {mode === 'cloze' ? (
          <ClozeExercise dictationId={current} onBack={() => setCurrent(null)} onModeChange={setMode} />
        ) : (
          <Exercise dictationId={current} onBack={() => setCurrent(null)} onModeChange={setMode} />
        )}
      </>
    )
  }

  const task = today.data?.tasks.find((t) => t.kind === 'dictation')
  const planned = new Set(task?.item_ids ?? [])
  const remaining = task?.remaining_ids ? new Set(task.remaining_ids) : null
  const list = all.data ?? []
  const todays = list.filter((d) => planned.has(d.id))
  const others = list.filter((d) => !planned.has(d.id))
  const levels = [...new Set(others.map((d) => d.level))].sort()
  const visibleOthers = levelFilter ? others.filter((d) => d.level === levelFilter) : others

  return (
    <>
      <h1>Chép chính tả</h1>
      <p className="page-intro">
        {mode === 'cloze'
          ? 'Nghe và điền nhanh 2–4 từ mấu chốt trong câu (giới từ, liên từ, số liệu, động từ) — luyện bắt chi tiết cực nhanh.'
          : 'Nghe từng câu rồi gõ lại. App đánh dấu từ đúng, từ sai mà không lộ đáp án, để bạn nghe lại và sửa đến khi đúng. Từ viết sai được đưa vào phần ôn từ vựng.'}
      </p>
      <div className="format-bar" role="group" aria-label="Chế độ luyện nghe chép">
        <button type="button" className={mode === 'full' ? 'chip active' : 'chip'} onClick={() => setMode('full')}>
          Chép toàn câu
        </button>
        <button type="button" className={mode === 'cloze' ? 'chip active' : 'chip'} onClick={() => setMode('cloze')}>
          Nghe điền khuyết
        </button>
      </div>
      {list.length === 0 && all.isSuccess && <p className="notice">Chưa có bài chép chính tả nào.</p>}
      {todays.length > 0 && (
        <>
          <h2>Bài hôm nay</h2>
          <ul className="list">
            {todays.map((d) => {
              const done = remaining !== null && !remaining.has(d.id)
              return (
                <li key={d.id}>
                  <button type="button" className="row" onClick={() => setCurrent(d.id)}>
                    <span className="fr">{d.title}</span>
                    <span className="muted">
                      {done ? 'Đã xong · ' : ''}{d.level}, {d.sentence_count} câu
                    </span>
                  </button>
                </li>
              )
            })}
          </ul>
        </>
      )}
      {others.length > 0 && (
        <details open={todays.length === 0}>
          <summary>Tất cả bài ({others.length})</summary>
          {levels.length > 1 && (
            <div className="format-bar" role="group" aria-label="Lọc theo cấp độ">
              <button
                type="button"
                className={levelFilter === '' ? 'chip active' : 'chip'}
                onClick={() => setLevelFilter('')}
              >
                Tất cả
              </button>
              {levels.map((lvl) => (
                <button
                  key={lvl}
                  type="button"
                  className={levelFilter === lvl ? 'chip active' : 'chip'}
                  onClick={() => setLevelFilter(lvl)}
                >
                  {lvl}
                </button>
              ))}
            </div>
          )}
          <ul className="list">
            {visibleOthers.map((d) => (
              <li key={d.id}>
                <button type="button" className="row" onClick={() => setCurrent(d.id)}>
                  <span className="fr">{d.title}</span><span className="muted">{d.level}, {d.sentence_count} câu</span>
                </button>
              </li>
            ))}
          </ul>
        </details>
      )}
    </>
  )
}
