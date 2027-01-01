import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { api, unwrap } from '../api/client'
import { useToday } from '../api/hooks'
import { FORMAT_NAMES, type Section, SECTION_NAMES, themeName } from '../api/types'
import { IconCheckCircle } from '../components/Icons'
import QuestionCard from '../components/QuestionCard'
import PageSkeleton from '../components/Skeleton'
import { localDay } from '../lib/today'

const TABS: { id: Section | 'all'; label: string }[] = [
  { id: 'all', label: 'Tất cả' },
  { id: 'listening', label: 'Nghe' },
  { id: 'structures', label: 'Ngữ pháp' },
  { id: 'reading', label: 'Đọc' },
]

function fold(text: string): string {
  return text.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase()
}

/** Short enough to finish in one go; the rest stays due. */
const BATCH = 20

const shortDate = (day: string) => day.split('-').reverse().slice(0, 2).join('/')

function dueText(stage: number, due: string | null | undefined, today: string): string {
  if (!due) return 'Đã nhớ'
  const left = stage === 0 ? 'cần đúng thêm 2 lần' : 'cần đúng thêm 1 lần'
  return due <= today ? `Đến hạn, ${left}` : `Ôn lại ngày ${shortDate(due)}, ${left}`
}

/** The day's share of the review, as set by the daily plan. */
function TodayReview({ onClose }: { onClose: () => void }) {
  const today = useToday()
  const task = today.data?.tasks.find((t) => t.kind === 'mistakes')
  if (today.error) return <p role="alert" className="error">{today.error.message}</p>
  if (!today.data || !today.isFetchedAfterMount) return <PageSkeleton lines={5} />
  return <Drill key={today.data.day} items={task?.remaining_ids ?? task?.item_ids ?? []} onClose={onClose} />
}

function Drill({ items, onClose }: { items: string[]; onClose: () => void }) {
  const qc = useQueryClient()
  const [queue] = useState(items) // keep the same questions while the lists refresh
  const [index, setIndex] = useState(0)
  const [right, setRight] = useState(0)
  const done = index >= queue.length

  function close() {
    for (const key of ['mistakes', 'review-counts', 'today']) void qc.invalidateQueries({ queryKey: [key] })
    onClose()
  }

  return (
    <>
      <header className="page-head">
        <h1>Ôn câu sai</h1>
        {!done && <span className="counter">Câu {index + 1} / {queue.length}</span>}
      </header>
      {!done && (
        <span className="session-progress" aria-hidden="true">
          <span style={{ width: `${Math.min(100, (index / queue.length) * 100)}%` }} />
        </span>
      )}
      {!done ? (
        <QuestionCard
          key={queue[index]}
          questionId={queue[index]}
          mode="practice"
          onAnswered={(a) => { if (a.result.correct) setRight((n) => n + 1) }}
          onNext={() => setIndex((i) => i + 1)}
        />
      ) : (
        <div className="done-box summary-card">
          <h2>{queue.length === 0 ? 'Hôm nay không còn câu sai nào cần ôn' : `Đúng ${right}/${queue.length} câu`}</h2>
          {queue.length > 0 && (
            <p className="muted">Câu vừa đúng lần đầu sẽ quay lại sau một tuần, đúng lần thứ hai thì rời sổ. Câu còn sai quay lại sau 2 ngày.</p>
          )}
          <div className="actions">
            <Link className="button" to="/">Về bài hôm nay</Link>
            <button type="button" className="secondary" onClick={close}>Về sổ lỗi sai</button>
          </div>
        </div>
      )}
      {!done && (
        <div className="actions">
          <button type="button" className="secondary" onClick={close}>Quay lại danh sách</button>
        </div>
      )}
    </>
  )
}

export default function Mistakes() {
  const [params, setParams] = useSearchParams()
  const [section, setSection] = useState<Section | 'all'>('all')
  const [includeFixed, setIncludeFixed] = useState(false)
  const [search, setSearch] = useState('')
  const [queue, setQueue] = useState<string[] | null>(null)

  const mistakes = useQuery({
    queryKey: ['mistakes', section, includeFixed],
    queryFn: () => unwrap(api.GET('/api/practice/mistakes', {
      params: {
        query: {
          ...(section === 'all' ? {} : { section }),
          include_fixed: includeFixed,
          limit: 1000,
        },
      },
    })),
  })

  if (queue !== null) return <Drill items={queue} onClose={() => setQueue(null)} />
  if (params.get('today')) return <TodayReview onClose={() => setParams({}, { replace: true })} />

  const allItems = mistakes.data ?? []
  const needle = fold(search.trim())
  const list = needle
    ? allItems.filter((m) =>
      fold(m.prompt).includes(needle)
      || fold(themeName(m.topic)).includes(needle)
      || fold(m.grammar_note_title ?? '').includes(needle),
    )
    : allItems
  const day = localDay()
  const due = list.filter((m) => m.due_day && m.due_day <= day)
    .sort((a, b) => (a.due_day ?? '').localeCompare(b.due_day ?? ''))
  const waiting = list.filter((m) => m.due_day && m.due_day > day)
  const batch = (due.length > 0 ? due : waiting).slice(0, BATCH).map((m) => m.question_id)

  return (
    <>
      <h1>Sổ lỗi sai</h1>
      <p className="page-intro">
        Câu sai quay lại sau 2 ngày, rồi thêm một lần nữa sau một tuần. Đúng cả hai lần thì câu đó rời khỏi sổ. Lịch mỗi ngày đã có sẵn một phần câu đến hạn.
      </p>
      <div className="tabs" role="tablist">
        {TABS.map((t) => (
          <button
            key={t.id}
            type="button"
            role="tab"
            aria-selected={section === t.id}
            className={section === t.id ? 'tab active' : 'tab'}
            onClick={() => setSection(t.id)}
          >
            {t.label}
          </button>
        ))}
      </div>
      <div className="toolbar">
        <label className="field inline">
          <input
            type="checkbox"
            checked={includeFixed}
            onChange={(e) => setIncludeFixed(e.target.checked)}
          />
          Hiện cả câu đã nhớ
        </label>
        {batch.length > 0 && (
          <button type="button" className={due.length > 0 ? undefined : 'secondary'} onClick={() => setQueue(batch)}>
            {due.length > 0 ? `Ôn ${batch.length} câu đến hạn` : `Ôn trước ${batch.length} câu`}
          </button>
        )}
      </div>
      {allItems.length > 0 && (
        <div className="filters">
          <input
            type="search"
            className="search-input"
            aria-label="Tìm trong sổ lỗi sai"
            placeholder="Tìm theo câu hỏi, bài ngữ pháp hoặc chủ đề…"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
      )}

      {list.length > 0 && (
        <p className="muted">{due.length} câu đến hạn, {waiting.length} câu chờ ôn lại.</p>
      )}

      {mistakes.isPending && <PageSkeleton lines={4} />}
      {mistakes.error && <p role="alert" className="error">{mistakes.error.message}</p>}
      {mistakes.data && allItems.length === 0 && (
        <section className="empty-state">
          <IconCheckCircle size={28} />
          <h2>Không có câu sai nào</h2>
          <p className="muted">Chưa có câu sai nào trong mục này. Tiếp tục luyện tập để kiểm tra kiến thức nhé!</p>
          <div className="actions">
            <Link className="button" to="/practice/listening">Luyện nghe</Link>
            <Link className="button secondary" to="/practice/reading">Luyện đọc</Link>
            <Link className="button secondary" to="/practice/structures">Luyện ngữ pháp</Link>
          </div>
        </section>
      )}
      {allItems.length > 0 && list.length === 0 && (
        <p className="muted">Không tìm thấy câu sai khớp từ khóa « {search} ».</p>
      )}
      {list.length > 0 && (
        <ul className="mistake-list">
          {[...due, ...list.filter((m) => !due.includes(m))].map((m) => (
            <li key={m.question_id} className="mistake-item">
              <div className="mistake-meta">
                <span className="level-tag">{m.level}</span>{' '}
                <span>{SECTION_NAMES[m.section] ?? m.section}</span>
                {m.format && <span className="muted"> · {FORMAT_NAMES[m.format] ?? m.format}</span>}
                <span className="muted"> · Sai {m.wrong_count} lần</span>
                <span className="muted"> · {dueText(m.stage ?? 0, m.due_day, day)}</span>
              </div>
              <p className="fr mistake-prompt">{m.prompt}</p>
              <div className="mistake-actions">
                <button
                  type="button"
                  className="secondary small"
                  onClick={() => setQueue([m.question_id])}
                >
                  Làm lại
                </button>
                {m.grammar_note_id ? (
                  <Link className="hint" to={`/knowledge/${m.grammar_note_id}`}>
                    Bài học: {m.grammar_note_title ?? m.grammar_note_id}
                  </Link>
                ) : (
                  <span className="hint">{themeName(m.topic)}</span>
                )}
              </div>
            </li>
          ))}
        </ul>
      )}
    </>
  )
}
