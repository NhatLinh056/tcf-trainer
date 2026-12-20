import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useRef, useState } from 'react'
import { api, unwrap } from '../api/client'
import { useToday } from '../api/hooks'
import type { CheckResult } from '../api/types'
import AccentKeyboard from '../components/AccentKeyboard'
import AudioPlayer from '../components/AudioPlayer'
import DiffView from '../components/DiffView'
import MarksView from '../components/MarksView'
import { useCtrlTap } from '../lib/ctrlTap'
import { insertAtCursor } from '../lib/insertAtCursor'
import { licenceInfo } from '../lib/licence'
import { localDay } from '../lib/today'

function Exercise({ dictationId, onBack }: { dictationId: string; onBack: () => void }) {
  const qc = useQueryClient()
  const box = useRef<HTMLTextAreaElement>(null)
  const [index, setIndex] = useState(0)
  const [typed, setTyped] = useState('')
  const [result, setResult] = useState<CheckResult | null>(null)
  const [hint, setHint] = useState<string | null>(null)
  const [replay, setReplay] = useState(0)
  useCtrlTap(() => setReplay((n) => n + 1))

  const detail = useQuery({
    queryKey: ['dictation', dictationId],
    queryFn: () => unwrap(api.GET('/api/dictations/{dictation_id}', { params: { path: { dictation_id: dictationId } } })),
  })
  const path = { dictation_id: dictationId, index }
  const check = useMutation({
    mutationFn: (reveal: boolean) => unwrap(api.POST('/api/dictations/{dictation_id}/sentences/{index}/check', {
      params: { path }, body: { typed, day: localDay(), reveal },
    })),
    onSuccess: (data) => {
      setResult(data)
      if (data.score) void qc.invalidateQueries({ queryKey: ['today'] })
    },
  })
  const hintQuery = useMutation({
    mutationFn: () => unwrap(api.GET('/api/dictations/{dictation_id}/sentences/{index}/hint', { params: { path } })),
    onSuccess: (data) => setHint(data.hint),
  })

  if (!detail.data) return <p className="muted">Đang tải…</p>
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

  if (finished) {
    return (
      <section>
        <h2>Xong bài «{d.title}»</h2>
        <div className="actions">
          <button type="button" onClick={onBack}>Chọn bài khác</button>
        </div>
      </section>
    )
  }

  return (
    <section>
      <header className="page-head">
        <h2 className="fr">{d.title}</h2>
        <span className="counter">Câu {index + 1} / {d.sentence_count}</span>
      </header>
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
              <button type="button" className="secondary" onClick={() => hintQuery.mutate()}>
                Gợi ý chữ đầu
              </button>
            )}
            {result && (
              <button type="button" className="secondary" onClick={() => check.mutate(true)}>
                Xem đáp án
              </button>
            )}
            <span className="hint">Ctrl: nghe lại. Enter: kiểm tra. Sửa từ sai rồi kiểm tra tiếp.</span>
          </div>
        </>
      )}
      {check.error && <p className="error">{check.error.message}</p>}

      {ended && result.score && (
        <section className={`feedback ${result.perfect ? 'ok' : 'bad'}`} aria-live="polite">
          <h3>
            {result.score.accuracy === 1
              ? 'Chính xác'
              : `${result.perfect ? 'Đã sửa đúng. Lần kiểm tra đầu đúng' : 'Lần kiểm tra đầu đúng'} ${Math.round(result.score.accuracy * 100)}%`}
          </h3>
          <p className="fr answer">{result.expected}</p>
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

  if (current) return <><h1>Chép chính tả</h1><Exercise dictationId={current} onBack={() => setCurrent(null)} /></>

  const planned = new Set(today.data?.tasks.find((t) => t.kind === 'dictation')?.item_ids ?? [])
  const list = all.data ?? []
  const todays = list.filter((d) => planned.has(d.id))
  const others = list.filter((d) => !planned.has(d.id))

  return (
    <>
      <h1>Chép chính tả</h1>
      <p className="page-intro">Nghe từng câu rồi gõ lại. App đánh dấu từ đúng, từ sai mà không lộ đáp án, để bạn nghe lại và sửa đến khi đúng. Từ viết sai được đưa vào phần ôn từ vựng.</p>
      {list.length === 0 && all.isSuccess && <p className="notice">Chưa có bài chép chính tả nào. Chạy scripts/import.ps1 để nhập bộ đề.</p>}
      {todays.length > 0 && (
        <>
          <h2>Bài hôm nay</h2>
          <ul className="list">
            {todays.map((d) => (
              <li key={d.id}>
                <button type="button" className="row" onClick={() => setCurrent(d.id)}>
                  <span className="fr">{d.title}</span><span className="muted">{d.level}, {d.sentence_count} câu</span>
                </button>
              </li>
            ))}
          </ul>
        </>
      )}
      {others.length > 0 && (
        <details open={todays.length === 0}>
          <summary>Tất cả bài ({others.length})</summary>
          <ul className="list">
            {others.map((d) => (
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
