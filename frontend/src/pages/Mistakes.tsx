import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api, unwrap } from '../api/client'
import { FORMAT_NAMES, type Section, SECTION_NAMES, themeName } from '../api/types'
import { IconCheckCircle } from '../components/Icons'
import QuestionCard from '../components/QuestionCard'
import PageSkeleton from '../components/Skeleton'

const TABS: { id: Section | 'all'; label: string }[] = [
  { id: 'all', label: 'Tất cả' },
  { id: 'listening', label: 'Nghe' },
  { id: 'structures', label: 'Ngữ pháp' },
  { id: 'reading', label: 'Đọc' },
]

function fold(text: string): string {
  return text.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase()
}

export default function Mistakes() {
  const qc = useQueryClient()
  const [section, setSection] = useState<Section | 'all'>('all')
  const [includeFixed, setIncludeFixed] = useState(false)
  const [search, setSearch] = useState('')
  const [queue, setQueue] = useState<string[] | null>(null)
  const [index, setIndex] = useState(0)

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

  function closeDrill() {
    setQueue(null)
    setIndex(0)
    void qc.invalidateQueries({ queryKey: ['mistakes'] })
  }

  if (queue !== null) {
    const done = index >= queue.length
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
            onNext={() => setIndex((i) => i + 1)}
          />
        ) : (
          <div className="done-box summary-card">
            <h2>Đã luyện xong lượt câu sai</h2>
            <div className="actions">
              <button type="button" onClick={closeDrill}>Về sổ lỗi sai</button>
            </div>
          </div>
        )}
        {!done && (
          <div className="actions">
            <button type="button" className="secondary" onClick={closeDrill}>Quay lại danh sách</button>
          </div>
        )}
      </>
    )
  }

  const allItems = mistakes.data ?? []
  const needle = fold(search.trim())
  const list = needle
    ? allItems.filter((m) =>
      fold(m.prompt).includes(needle)
      || fold(themeName(m.topic)).includes(needle)
      || fold(m.grammar_note_title ?? '').includes(needle),
    )
    : allItems

  return (
    <>
      <h1>Sổ lỗi sai</h1>
      <p className="page-intro">
        Các câu luyện tập bạn từng làm sai, xếp theo lần sai gần nhất. Làm đúng lại để xoá khỏi danh sách mặc định.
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
          Hiện cả câu đã làm đúng lại
        </label>
        {list.length > 0 && (
          <button type="button" onClick={() => { setQueue(list.map((m) => m.question_id)); setIndex(0) }}>
            Luyện lại {list.length} câu sai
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
          {list.map((m) => (
            <li key={m.question_id} className="mistake-item">
              <div className="mistake-meta">
                <span className="level-tag">{m.level}</span>{' '}
                <span>{SECTION_NAMES[m.section] ?? m.section}</span>
                {m.format && <span className="muted"> · {FORMAT_NAMES[m.format] ?? m.format}</span>}
                <span className="muted"> · Sai {m.wrong_count} lần</span>
                <span className="muted"> · {m.last_day.split('-').reverse().join('/')}</span>
              </div>
              <p className="fr mistake-prompt">{m.prompt}</p>
              <div className="mistake-actions">
                <button
                  type="button"
                  className="secondary small"
                  onClick={() => { setQueue([m.question_id]); setIndex(0) }}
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
