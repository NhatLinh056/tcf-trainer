import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api, unwrap } from '../api/client'
import { type Bookmark, FORMAT_NAMES, type Section, SECTION_NAMES, themeName } from '../api/types'
import QuestionCard from '../components/QuestionCard'
import { localDay } from '../lib/today'

const TABS: { id: Section | 'all'; label: string }[] = [
  { id: 'all', label: 'Tất cả' },
  { id: 'listening', label: 'Nghe' },
  { id: 'structures', label: 'Ngữ pháp' },
  { id: 'reading', label: 'Đọc' },
]

const LEVELS = ['all', 'A2', 'B1', 'B2', 'C1'] as const

function BookmarkRow({
  item,
  onPractice,
  onChanged,
}: {
  item: Bookmark
  onPractice: (id: string) => void
  onChanged: () => void
}) {
  const [editing, setEditing] = useState(false)
  const [draft, setDraft] = useState(item.note)

  const saveNote = useMutation({
    mutationFn: () => unwrap(api.PUT('/api/questions/{question_id}/bookmark', {
      params: { path: { question_id: item.question_id } },
      body: { note: draft.trim(), day: localDay() },
    })),
    onSuccess: () => {
      setEditing(false)
      onChanged()
    },
  })

  const remove = useMutation({
    mutationFn: () => unwrap(api.DELETE('/api/questions/{question_id}/bookmark', {
      params: { path: { question_id: item.question_id } },
    })),
    onSuccess: () => onChanged(),
  })

  return (
    <li className="mistake-item">
      <div className="mistake-meta">
        <span className="level-tag">{item.level}</span>{' '}
        <span>{SECTION_NAMES[item.section] ?? item.section}</span>
        {item.format && <span className="muted"> · {FORMAT_NAMES[item.format] ?? item.format}</span>}
        <span className="muted"> · {item.day.split('-').reverse().join('/')}</span>
      </div>
      <p className="fr mistake-prompt">{item.prompt}</p>
      {!editing && item.note && (
        <p className="bookmark-note-preview">{item.note}</p>
      )}
      {editing && (
        <form
          className="bookmark-note-form"
          onSubmit={(e) => {
            e.preventDefault()
            saveNote.mutate()
          }}
        >
          <textarea
            aria-label={`Ghi chú cho ${item.question_id}`}
            rows={2}
            maxLength={1000}
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            placeholder="Ghi nhớ bẫy hoặc mẹo giải…"
          />
          <div className="actions" style={{ marginTop: 8 }}>
            <button type="submit" className="small" disabled={saveNote.isPending}>Lưu ghi chú</button>
            <button
              type="button"
              className="secondary small"
              onClick={() => { setDraft(item.note); setEditing(false) }}
            >
              Hủy
            </button>
          </div>
          {saveNote.error && <p className="error">{saveNote.error.message}</p>}
        </form>
      )}
      <div className="mistake-actions">
        <button type="button" className="secondary small" onClick={() => onPractice(item.question_id)}>
          Làm lại
        </button>
        <button
          type="button"
          className="secondary small"
          onClick={() => { setDraft(item.note); setEditing((v) => !v) }}
        >
          {item.note ? 'Sửa ghi chú' : 'Thêm ghi chú'}
        </button>
        <button
          type="button"
          className="link"
          disabled={remove.isPending}
          onClick={() => remove.mutate()}
        >
          Bỏ lưu
        </button>
        {item.grammar_note_id ? (
          <Link className="hint" to={`/knowledge/${item.grammar_note_id}`}>
            Bài học: {item.grammar_note_title ?? item.grammar_note_id}
          </Link>
        ) : (
          <span className="hint">{themeName(item.topic)}</span>
        )}
      </div>
      {remove.error && <p className="error">{remove.error.message}</p>}
    </li>
  )
}

export default function Bookmarks() {
  const qc = useQueryClient()
  const [section, setSection] = useState<Section | 'all'>('all')
  const [level, setLevel] = useState<(typeof LEVELS)[number]>('all')
  const [queue, setQueue] = useState<string[] | null>(null)
  const [index, setIndex] = useState(0)

  const bookmarks = useQuery({
    queryKey: ['bookmarks', section, level],
    queryFn: () => unwrap(api.GET('/api/bookmarks', {
      params: {
        query: {
          ...(section === 'all' ? {} : { section }),
          ...(level === 'all' ? {} : { level }),
          limit: 200,
        },
      },
    })),
  })

  function refresh() {
    void qc.invalidateQueries({ queryKey: ['bookmarks'] })
    void qc.invalidateQueries({ queryKey: ['practice-filters'] })
  }

  function closeDrill() {
    setQueue(null)
    setIndex(0)
    refresh()
  }

  if (queue !== null) {
    const done = index >= queue.length
    return (
      <>
        <header className="page-head">
          <h1>Ôn câu đã lưu</h1>
          {!done && <span className="counter">Câu {index + 1} / {queue.length}</span>}
        </header>
        {!done ? (
          <QuestionCard
            key={queue[index]}
            questionId={queue[index]}
            mode="practice"
            onNext={() => setIndex((i) => i + 1)}
          />
        ) : (
          <div className="done-box">
            <h2>Đã luyện xong lượt câu đã lưu</h2>
            <div className="actions">
              <button type="button" onClick={closeDrill}>Về danh sách câu đã lưu</button>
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

  const list = bookmarks.data ?? []

  return (
    <>
      <h1>Câu đã lưu</h1>
      <p className="page-intro">
        Lưu những câu hay, câu có bẫy tinh vi hoặc câu đoán đúng may mắn để ôn lại trước khi thi.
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
        <div className="format-bar" role="group" aria-label="Lọc theo cấp độ" style={{ margin: 0 }}>
          {LEVELS.map((lvl) => (
            <button
              key={lvl}
              type="button"
              className={level === lvl ? 'chip active' : 'chip'}
              onClick={() => setLevel(lvl)}
            >
              {lvl === 'all' ? 'Tất cả cấp' : lvl}
            </button>
          ))}
        </div>
        {list.length > 0 && (
          <button type="button" onClick={() => { setQueue(list.map((b) => b.question_id)); setIndex(0) }}>
            Luyện lại {list.length} câu đã lưu
          </button>
        )}
      </div>

      {bookmarks.isPending && <p className="muted">Đang tải…</p>}
      {bookmarks.error && <p role="alert" className="error">{bookmarks.error.message}</p>}
      {bookmarks.data && list.length === 0 && (
        <p className="notice">Chưa có câu đã lưu nào. Bấm « ☆ Lưu câu » khi luyện tập để thêm vào đây.</p>
      )}
      {list.length > 0 && (
        <ul className="mistake-list">
          {list.map((item) => (
            <BookmarkRow
              key={item.question_id}
              item={item}
              onPractice={(id) => { setQueue([id]); setIndex(0) }}
              onChanged={refresh}
            />
          ))}
        </ul>
      )}
    </>
  )
}
