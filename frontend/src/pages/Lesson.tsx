import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { api, unwrap } from '../api/client'
import { SECTION_NAMES } from '../api/types'
import ClickableText from '../components/ClickableText'
import { IconBookmark, IconCheck, IconPrinter } from '../components/Icons'
import NoteText from '../components/NoteText'
import QuestionCard from '../components/QuestionCard'
import PageSkeleton from '../components/Skeleton'
import { useToast } from '../components/Toast'
import { localDay } from '../lib/today'

function PlayButton({ src, label }: { src: string; label: string }) {
  const audio = useRef<{ src: string; el: HTMLAudioElement } | null>(null)
  return (
    <button
      type="button"
      className="play"
      aria-label={`Nghe: ${label}`}
      title="Nghe"
      onClick={() => {
        if (!audio.current || audio.current.src !== src) {
          audio.current = { src, el: new Audio(src) }
        }
        audio.current.el.currentTime = 0
        const p = audio.current.el.play()
        if (p && typeof p.catch === 'function') p.catch(() => {})
      }}
    >
      <svg viewBox="0 0 16 16" width="14" height="14" aria-hidden="true"><path d="M4 2.5v11l9-5.5z" fill="currentColor" /></svg>
    </button>
  )
}

function LessonPinControl({
  noteId,
  initialPinned,
  initialNote,
}: {
  noteId: string
  initialPinned: boolean
  initialNote: string
}) {
  const qc = useQueryClient()
  const { showToast } = useToast()
  const [pinned, setPinned] = useState(initialPinned)
  const [note, setNote] = useState(initialNote)
  const [draft, setDraft] = useState(initialNote)
  const [open, setOpen] = useState(false)

  const save = useMutation({
    mutationFn: (payload: { pinned: boolean; note: string }) => unwrap(
      api.PUT('/api/grammar-notes/{note_id}/bookmark', {
        params: { path: { note_id: noteId } },
        body: { pinned: payload.pinned, note: payload.note.trim(), day: localDay() },
      })
    ),
    onSuccess: (_data, payload) => {
      const wasOpen = open
      setPinned(payload.pinned)
      setNote(payload.note.trim())
      setDraft(payload.note.trim())
      setOpen(false)
      showToast(wasOpen ? 'Đã lưu ghi chú bài học' : payload.pinned ? 'Đã ghim vào sổ tay' : 'Đã bỏ ghim bài học', payload.pinned || wasOpen ? 'ok' : 'info')
      void qc.invalidateQueries({ queryKey: ['grammar-notes'] })
      void qc.invalidateQueries({ queryKey: ['grammar-note', noteId] })
    },
  })

  return (
    <div className="lesson-pin print-hide">
      <div className="bookmark-bar">
        <button
          type="button"
          className={pinned ? 'bookmark-btn active' : 'bookmark-btn'}
          aria-pressed={pinned}
          disabled={save.isPending} aria-busy={save.isPending}
          onClick={() => save.mutate({ pinned: !pinned, note })}
        >
          <IconBookmark size={14} filled={pinned} />
          <span>{pinned ? 'Đã ghim vào sổ tay' : 'Ghim vào sổ tay'}</span>
        </button>
        <button
          type="button"
          className="link"
          onClick={() => { setDraft(note); setOpen((v) => !v) }}
        >
          {open ? 'Ẩn ghi chú' : note ? 'Sửa ghi chú riêng' : 'Ghi chú riêng'}
        </button>
      </div>
      {!open && note && (
        <p className="bookmark-note-preview">{note}</p>
      )}
      {open && (
        <form
          className="bookmark-note-form"
          onSubmit={(e) => {
            e.preventDefault()
            save.mutate({ pinned, note: draft })
          }}
        >
          <textarea
            aria-label="Ghi chú riêng cho bài học"
            rows={2}
            maxLength={2000}
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            placeholder="Mẹo nhớ nhanh, ví dụ tự đặt, lưu ý dễ nhầm…"
          />
          <div className="actions actions-tight-top">
            <button type="submit" className="secondary small" disabled={save.isPending} aria-busy={save.isPending}>Lưu ghi chú</button>
          </div>
        </form>
      )}
      {save.error && <p className="error">{save.error.message}</p>}
    </div>
  )
}

export default function Lesson() {
  const { noteId = '' } = useParams()
  return <LessonBody key={noteId} noteId={noteId} />
}

function LessonBody({ noteId }: { noteId: string }) {
  const qc = useQueryClient()
  const [step, setStep] = useState(0)
  const [drillId, setDrillId] = useState<string | null>(null)
  const note = useQuery({
    queryKey: ['grammar-note', noteId],
    queryFn: () => unwrap(api.GET('/api/grammar-notes/{note_id}', { params: { path: { note_id: noteId } } })),
  })
  const notes = useQuery({
    queryKey: ['grammar-notes'],
    queryFn: () => unwrap(api.GET('/api/grammar-notes')),
    enabled: Boolean(note.data),
  })
  const done = useMutation({
    mutationFn: () => unwrap(api.POST('/api/lessons/{note_id}/done', {
      params: { path: { note_id: noteId } }, body: { day: localDay() },
    })),
    onSuccess: () => {
      for (const key of ['grammar-notes', 'grammar-refresher', 'today', 'path']) {
        void qc.invalidateQueries({ queryKey: [key] })
      }
    },
  })

  const checks = note.data?.quick_check_ids ?? []
  const finishedChecks = checks.length > 0 && step >= checks.length
  const { mutate, isIdle } = done
  useEffect(() => {
    if (finishedChecks && isIdle) mutate()
  }, [finishedChecks, isIdle, mutate])

  if (note.error) return <p className="error">{note.error.message}</p>
  if (!note.data) return <PageSkeleton lines={6} />
  const n = note.data
  const sameCategory = (notes.data ?? []).filter((item) => item.category === n.category)
  const currentIdx = sameCategory.findIndex((item) => item.id === noteId)
  const prevNote = currentIdx > 0 ? sameCategory[currentIdx - 1] : null
  const nextNote = currentIdx >= 0 && currentIdx + 1 < sameCategory.length ? sameCategory[currentIdx + 1] : null
  const related = n.related_questions ?? []
  const sameLevel = sameCategory.filter((item) => item.level === n.level)

  return (
    <div className="lesson-layout">
      <article className="lesson">
        <p className="crumbs"><Link to="/knowledge">Kiến thức</Link></p>
        <header className="lesson-head">
          <div className="lesson-head-top">
            <div className="page-head-meta">
              <span className="level-tag">{n.level}</span>
              {n.last_reviewed_day && (
                <span className="hint">
                  Đã học gần nhất: {n.last_reviewed_day.split('-').reverse().join('/')}
                </span>
              )}
            </div>
            <button
              type="button"
              className="secondary small button-icon print-hide"
              onClick={() => window.print()}
            >
              <IconPrinter size={14} />
              <span>In bài</span>
            </button>
          </div>
          <h1 className="fr">{n.title}</h1>
        </header>

        <LessonPinControl
          key={`${n.id}-${n.pinned ? '1' : '0'}-${n.personal_note ?? ''}`}
          noteId={n.id}
          initialPinned={Boolean(n.pinned)}
          initialNote={n.personal_note ?? ''}
        />

        <NoteText text={n.body_md} />

        {n.examples.length > 0 && (
          <section>
            <h2>Ví dụ</h2>
            <ul className="examples">
              {n.examples.map((ex) => (
                <li key={ex.fr}>
                  {ex.audio_url ? <PlayButton src={ex.audio_url} label={ex.fr} /> : <span className="play-gap" />}
                  <ClickableText as="span" className="fr ex-fr" text={ex.fr} />
                  <span className="ex-vi">{ex.vi}</span>
                </li>
              ))}
            </ul>
          </section>
        )}

        {n.pitfalls_vi && (
          <section className="pitfalls">
            <h2>Lỗi hay gặp</h2>
            <NoteText text={n.pitfalls_vi} />
          </section>
        )}

        {related.length > 0 && (
          <section className="related-questions print-hide">
            <h2>Câu bạn từng sai & đã lưu liên quan</h2>
            {drillId ? (
              <div className="related-drill">
                <QuestionCard
                  key={drillId}
                  questionId={drillId}
                  mode="practice"
                  onNext={() => setDrillId(null)}
                />
                <div className="actions">
                  <button type="button" className="secondary small" onClick={() => setDrillId(null)}>
                    Đóng câu hỏi
                  </button>
                </div>
              </div>
            ) : (
              <ul className="mistake-list">
                {related.map((rq) => (
                  <li key={rq.question_id} className="mistake-item">
                    <div className="mistake-meta">
                      <span className="level-tag">{rq.level}</span>{' '}
                      <span>{SECTION_NAMES[rq.section] ?? rq.section}</span>
                      {rq.wrong_count > 0 && <span className="wrong-count">Sai {rq.wrong_count} lần</span>}
                      {rq.bookmarked && <span className="pin-badge">Đã lưu</span>}
                    </div>
                    <p className="fr mistake-prompt">{rq.prompt}</p>
                    {rq.bookmark_note && <p className="bookmark-note-preview">{rq.bookmark_note}</p>}
                    <button
                      type="button"
                      className="secondary small"
                      onClick={() => setDrillId(rq.question_id)}
                    >
                      Làm lại ngay
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </section>
        )}

        {done.isSuccess ? (
          <section className="feedback ok" aria-live="polite">
            <h3>Đã học xong bài này.</h3>
            <div className="actions">
              {nextNote && <Link className="button" to={`/knowledge/${nextNote.id}`}>Bài tiếp: {nextNote.title}</Link>}
              <Link className={nextNote ? 'button secondary' : 'button'} to="/path">Về lộ trình</Link>
              <Link className="button secondary" to="/knowledge">Bài khác</Link>
            </div>
          </section>
        ) : checks.length > 0 ? (
          !finishedChecks && (
            <section className="quick-check">
              <h2>Kiểm tra nhanh <span className="counter">{step + 1} / {checks.length}</span></h2>
              <QuestionCard key={checks[step]} questionId={checks[step]} mode="practice"
                onNext={() => setStep((s) => s + 1)} />
            </section>
          )
        ) : (
          <div className="actions">
            <button type="button" onClick={() => done.mutate()} disabled={done.isPending} aria-busy={done.isPending}>Đánh dấu đã học</button>
          </div>
        )}
        {done.error && <p className="error">{done.error.message}</p>}

        {(prevNote || nextNote) && (
          <nav className="lesson-nav" aria-label="Chuyển bài">
            {prevNote ? <Link to={`/knowledge/${prevNote.id}`}><span className="muted">Bài trước</span>{prevNote.title}</Link> : <span />}
            {nextNote ? <Link to={`/knowledge/${nextNote.id}`}><span className="muted">Bài sau</span>{nextNote.title}</Link> : <span />}
          </nav>
        )}
      </article>
      {sameLevel.length > 1 && (
        <aside className="lesson-aside print-hide">
          <h2>{n.category === 'strategy' ? 'Mẹo làm bài' : `Các bài ${n.level}`}</h2>
          <ol>
            {sameLevel.map((item) => (
              <li key={item.id}>
                <Link to={`/knowledge/${item.id}`} aria-current={item.id === noteId ? 'page' : undefined}>
                  <span className="fr">{item.title}</span>
                  {item.read && <IconCheck size={14} />}
                </Link>
              </li>
            ))}
          </ol>
        </aside>
      )}
    </div>
  )
}
