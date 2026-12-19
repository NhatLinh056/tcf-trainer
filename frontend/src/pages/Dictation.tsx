import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useRef, useState } from 'react'
import { api, unwrap } from '../api/client'
import { useToday } from '../api/hooks'
import type { CheckResult } from '../api/types'
import AccentKeyboard from '../components/AccentKeyboard'
import AudioPlayer from '../components/AudioPlayer'
import DiffView from '../components/DiffView'
import { insertAtCursor } from '../lib/insertAtCursor'
import { localDay } from '../lib/today'

function firstLetters(sentence: string): string {
  return sentence.replace(/[\p{L}][\p{L}'’-]*/gu, (w) => w[0] + '_'.repeat(Math.min(w.length - 1, 6)))
}

function Exercise({ dictationId, onBack }: { dictationId: string; onBack: () => void }) {
  const qc = useQueryClient()
  const box = useRef<HTMLTextAreaElement>(null)
  const [index, setIndex] = useState(0)
  const [typed, setTyped] = useState('')
  const [result, setResult] = useState<CheckResult | null>(null)
  const [hint, setHint] = useState<string | null>(null)
  const [lastExpected, setLastExpected] = useState<string | null>(null)

  const detail = useQuery({
    queryKey: ['dictation', dictationId],
    queryFn: () => unwrap(api.GET('/api/dictations/{dictation_id}', { params: { path: { dictation_id: dictationId } } })),
  })
  const check = useMutation({
    mutationFn: () => unwrap(api.POST('/api/dictations/{dictation_id}/sentences/{index}/check', {
      params: { path: { dictation_id: dictationId, index } },
      body: { typed, day: localDay() },
    })),
    onSuccess: (data) => {
      setResult(data)
      setLastExpected(data.expected)
      void qc.invalidateQueries({ queryKey: ['today'] })
    },
  })

  if (!detail.data) return <p className="muted">Đang tải…</p>
  const d = detail.data
  const finished = index >= d.sentence_count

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

  function nextSentence() {
    setIndex((i) => i + 1)
    setTyped('')
    setResult(null)
    setHint(null)
    setLastExpected(null)
  }

  function retry() {
    setResult(null)
    box.current?.focus()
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

  const perfect = result?.score.accuracy === 1

  return (
    <section>
      <header className="page-head">
        <h2 className="fr">{d.title}</h2>
        <span className="counter">Câu {index + 1} / {d.sentence_count}</span>
      </header>
      <AudioPlayer key={`${d.id}-${index}`} src={d.audio_urls[index]} mode="practice" />

      <div className="seyes">
        <textarea
          ref={box}
          aria-label="Câu bạn nghe được"
          value={typed}
          onChange={(e) => setTyped(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
              e.preventDefault()
              if (!result && typed.trim()) check.mutate()
            }
          }}
          spellCheck={false}
          autoCapitalize="off"
          autoComplete="off"
          lang="fr"
          rows={3}
          readOnly={!!result}
          placeholder="Gõ câu bạn nghe được…"
        />
      </div>
      <AccentKeyboard onInsert={insert} />
      {hint && <p className="hint-line fr" aria-label="Gợi ý">{hint}</p>}

      {!result && (
        <div className="actions">
          <button type="button" onClick={() => check.mutate()} disabled={!typed.trim() || check.isPending}>
            Kiểm tra
          </button>
          {lastExpected && !hint && (
            <button type="button" className="secondary" onClick={() => setHint(firstLetters(lastExpected))}>
              Gợi ý chữ đầu
            </button>
          )}
          <span className="hint">Enter để kiểm tra, Shift+Enter để xuống dòng.</span>
        </div>
      )}
      {check.error && <p className="error">{check.error.message}</p>}

      {result && (
        <section className={`feedback ${perfect ? 'ok' : 'bad'}`} aria-live="polite">
          <h3>{perfect ? 'Chính xác' : `Đúng ${Math.round(result.score.accuracy * 100)}%`}</h3>
          <DiffView tokens={result.score.tokens} />
          {result.added_entry_ids.length > 0 && (
            <p className="muted">Đã thêm {result.added_entry_ids.length} từ vào danh sách ôn tập.</p>
          )}
          <div className="actions">
            <button type="button" onClick={nextSentence} autoFocus>Câu tiếp</button>
            {!perfect && <button type="button" className="secondary" onClick={retry}>Sửa và kiểm tra lại</button>}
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
      <p className="page-intro">Nghe từng câu rồi gõ lại. App chấm từng từ và đưa những từ bạn viết sai vào phần ôn từ vựng.</p>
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
