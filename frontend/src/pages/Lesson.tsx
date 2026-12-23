import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { api, unwrap } from '../api/client'
import ClickableText from '../components/ClickableText'
import { IconPrinter } from '../components/Icons'
import NoteText from '../components/NoteText'
import QuestionCard from '../components/QuestionCard'
import PageSkeleton from '../components/Skeleton'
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

export default function Lesson() {
  const { noteId = '' } = useParams()
  return <LessonBody key={noteId} noteId={noteId} />
}

function LessonBody({ noteId }: { noteId: string }) {
  const qc = useQueryClient()
  const [step, setStep] = useState(0)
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
      for (const key of ['grammar-notes', 'today', 'path']) void qc.invalidateQueries({ queryKey: [key] })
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

  return (
    <article className="lesson">
      <p className="crumbs"><Link to="/knowledge">Kiến thức</Link></p>
      <header className="lesson-head">
        <div className="lesson-head-top">
          <span className="level-tag">{n.level}</span>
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
          <button type="button" onClick={() => done.mutate()} disabled={done.isPending}>Đánh dấu đã học</button>
        </div>
      )}
      {done.error && <p className="error">{done.error.message}</p>}

      {(prevNote || nextNote) && (
        <nav className="lesson-nav" aria-label="Chuyển bài">
          {prevNote ? <Link to={`/knowledge/${prevNote.id}`}>← {prevNote.title}</Link> : <span />}
          {nextNote ? <Link to={`/knowledge/${nextNote.id}`}>{nextNote.title} →</Link> : <span />}
        </nav>
      )}
    </article>
  )
}
