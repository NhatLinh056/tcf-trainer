import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, unwrap } from '../api/client'
import type { AttemptResult } from '../api/types'
import { licenceInfo } from '../lib/licence'
import { localDay } from '../lib/today'
import AudioPlayer from './AudioPlayer'
import ClickableText from './ClickableText'
import { IconBookmark, IconCheckCircle, IconXCircle } from './Icons'
import NoteText from './NoteText'
import type { Reviewed } from './ReviewList'
import PageSkeleton from './Skeleton'
import { useToast } from './Toast'

const LETTERS = ['A', 'B', 'C', 'D']
/** A click this soon after the previous answer is a stray double-click, not a new answer. */
const CLICK_GUARD_MS = 400
let lastAnswerAt = 0

interface Props {
  questionId: string
  sessionId?: number
  deadline?: number
  /** exam: one listen, with feedback. placement, checkpoint and mock (mock exam): no
   *  feedback, the next question comes straight away. */
  mode: 'practice' | 'exam' | 'placement' | 'checkpoint' | 'mock'
  onNext: () => void
  /** Called with every answer, so test pages can review the answers at the end. */
  onAnswered?: (answered: Reviewed) => void
}

function FlagQuestion({ questionId }: { questionId: string }) {
  const [open, setOpen] = useState(false)
  const [reason, setReason] = useState('')
  const flag = useMutation({
    mutationFn: () => unwrap(api.POST('/api/questions/{question_id}/flag', {
      params: { path: { question_id: questionId } }, body: { reason: reason.trim(), day: localDay() },
    })),
  })
  if (flag.isSuccess) return <p className="muted">Đã báo lỗi. Câu này sẽ không xuất hiện nữa cho đến khi được sửa.</p>
  if (!open) return <button type="button" className="link" onClick={() => setOpen(true)}>Báo lỗi câu này</button>
  return (
    <form className="flag-form" onSubmit={(e) => { e.preventDefault(); if (reason.trim()) flag.mutate() }}>
      <label>
        Lỗi gì?
        <textarea rows={2} value={reason} maxLength={1000} onChange={(e) => setReason(e.target.value)} />
      </label>
      <button type="submit" className="secondary" disabled={!reason.trim() || flag.isPending} aria-busy={flag.isPending}>Gửi báo lỗi</button>
      {flag.error && <p className="error">{flag.error.message}</p>}
    </form>
  )
}

function BookmarkControl({
  questionId,
  initialBookmarked,
  initialNote,
}: {
  questionId: string
  initialBookmarked: boolean
  initialNote: string
}) {
  const qc = useQueryClient()
  const { showToast } = useToast()
  const [saved, setSaved] = useState(initialBookmarked)
  const [note, setNote] = useState(initialNote)
  const [draft, setDraft] = useState(initialNote)
  const [open, setOpen] = useState(false)

  function invalidate() {
    void qc.invalidateQueries({ queryKey: ['question', questionId] })
    void qc.invalidateQueries({ queryKey: ['bookmarks'] })
    void qc.invalidateQueries({ queryKey: ['practice-filters'] })
  }

  const upsert = useMutation({
    mutationFn: (text: string) => unwrap(api.PUT('/api/questions/{question_id}/bookmark', {
      params: { path: { question_id: questionId } },
      body: { note: text.trim(), day: localDay() },
    })),
    onSuccess: (_data, text) => {
      const wasOpen = open
      setSaved(true)
      setNote(text.trim())
      setDraft(text.trim())
      setOpen(false)
      showToast(wasOpen ? 'Đã lưu ghi chú' : 'Đã lưu câu', 'ok')
      invalidate()
    },
  })

  const remove = useMutation({
    mutationFn: () => unwrap(api.DELETE('/api/questions/{question_id}/bookmark', {
      params: { path: { question_id: questionId } },
    })),
    onSuccess: () => {
      setSaved(false)
      setNote('')
      setDraft('')
      setOpen(false)
      showToast('Đã bỏ lưu câu', 'info')
      invalidate()
    },
  })

  const pending = upsert.isPending || remove.isPending

  return (
    <div className="bookmark-control">
      <div className="bookmark-bar">
        <button
          type="button"
          className={saved ? 'bookmark-btn active' : 'bookmark-btn'}
          aria-pressed={saved}
          disabled={pending}
          onClick={() => (saved ? remove.mutate() : upsert.mutate(note))}
        >
          <IconBookmark size={14} filled={saved} />
          <span>{saved ? 'Đã lưu' : 'Lưu câu'}</span>
        </button>
        {saved && (
          <button
            type="button"
            className="link"
            onClick={() => { setDraft(note); setOpen((v) => !v) }}
          >
            {open ? 'Ẩn ghi chú' : note ? 'Sửa ghi chú' : 'Ghi chú'}
          </button>
        )}
      </div>
      {open && saved && (
        <form
          className="bookmark-note-form"
          onSubmit={(e) => {
            e.preventDefault()
            upsert.mutate(draft)
          }}
        >
          <textarea
            aria-label="Ghi chú cá nhân"
            rows={2}
            maxLength={1000}
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            placeholder="Ghi nhớ từ mới, bẫy hoặc mẹo giải…"
          />
          <div className="actions actions-tight-top">
            <button type="submit" className="secondary small" disabled={pending}>Lưu ghi chú</button>
          </div>
        </form>
      )}
      {(upsert.error || remove.error) && (
        <p className="error">{(upsert.error ?? remove.error)?.message}</p>
      )}
    </div>
  )
}

function GrammarNote({ id }: { id: string }) {
  const note = useQuery({
    queryKey: ['grammar-note', id],
    queryFn: () => unwrap(api.GET('/api/grammar-notes/{note_id}', { params: { path: { note_id: id } } })),
  })
  if (!note.data) return null
  return (
    <div className="grammar-note">
      <h3>{note.data.title}</h3>
      <NoteText text={note.data.body_md} />
      <p className="hint mb-0">
        <Link to={`/knowledge/${id}`}>Mở bài học đầy đủ (có ví dụ nghe)</Link>
      </p>
    </div>
  )
}

export default function QuestionCard({ questionId, sessionId, deadline, mode, onNext, onAnswered }: Props) {
  const qc = useQueryClient()
  const [chosen, setChosen] = useState<number | null>(null)
  const [result, setResult] = useState<AttemptResult | null>(null)
  const [showNote, setShowNote] = useState(false)
  const [replay, setReplay] = useState(0)
  const question = useQuery({
    queryKey: ['question', questionId],
    queryFn: () => unwrap(api.GET('/api/questions/{question_id}', { params: { path: { question_id: questionId } } })),
  })
  const attempt = useMutation({
    mutationKey: ['answer', mode, sessionId],
    mutationFn: (index: number) =>
      unwrap(api.POST('/api/attempts', {
        body: {
          question_id: questionId, session_id: sessionId, chosen: index, day: localDay(),
          mode: mode === 'mock' ? 'exam' : mode === 'placement' || mode === 'checkpoint' ? mode : 'practice',
        },
      })),
    onSuccess: (data, index) => {
      if (question.data) onAnswered?.({ question: question.data, chosen: index, result: data })
      void qc.invalidateQueries({ queryKey: ['today'] })
      void qc.invalidateQueries({ queryKey: ['stats'] })
      if (mode === 'placement' || mode === 'checkpoint' || mode === 'mock') onNext()
      else setResult(data)
    },
  })

  const qData = question.data

  useEffect(() => {
    if (!qData) return
    function onKeyDown(e: KeyboardEvent) {
      if (e.metaKey || e.ctrlKey || e.altKey) return
      const target = e.target as HTMLElement | null
      if (
        target &&
        (target.tagName === 'INPUT' ||
          target.tagName === 'TEXTAREA' ||
          target.tagName === 'SELECT' ||
          target.isContentEditable)
      ) {
        return
      }
      if (!result && !attempt.isPending) {
        const lower = e.key.toLowerCase()
        const idx =
          lower >= '1' && lower <= '4'
            ? Number(lower) - 1
            : lower >= 'a' && lower <= 'd'
              ? lower.charCodeAt(0) - 97
              : -1
        if (idx >= 0 && idx < qData!.options.length) {
          if (deadline !== undefined && Date.now() >= deadline) return
          const sinceLast = Date.now() - lastAnswerAt
          if (sinceLast >= 0 && sinceLast < CLICK_GUARD_MS) return
          e.preventDefault()
          lastAnswerAt = Date.now()
          setChosen(idx)
          attempt.mutate(idx)
          return
        }
      } else if (result && e.key === 'Enter') {
        if (target?.tagName === 'BUTTON' || target?.tagName === 'A') return
        e.preventDefault()
        onNext()
        return
      }
      if (
        e.key.toLowerCase() === 'r' &&
        qData!.section === 'listening' &&
        (mode === 'practice' || result !== null)
      ) {
        e.preventDefault()
        setReplay((n) => n + 1)
      }
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [qData, result, attempt, deadline, mode, onNext])

  if (question.isError) return <p className="error">{question.error.message}</p>
  if (!qData) return <PageSkeleton lines={3} />
  const q = qData

  function choose(index: number) {
    if (result || attempt.isPending || (deadline !== undefined && Date.now() >= deadline)) return
    const sinceLast = Date.now() - lastAnswerAt
    if (sinceLast >= 0 && sinceLast < CLICK_GUARD_MS) return
    lastAnswerAt = Date.now()
    setChosen(index)
    attempt.mutate(index)
  }

  function optionClass(index: number) {
    if (!result) return chosen === index ? 'option chosen' : 'option'
    if (index === result.answer) return 'option right'
    if (index === chosen) return 'option wrong'
    return 'option'
  }

  const workPane = (
    <div className="question-work">
      {q.section === 'listening' && (
        <AudioPlayer key={q.id} src={q.audio_url}
          mode={mode === 'practice' || result ? 'practice' : 'exam'} replay={replay} />
      )}
      <p className="prompt fr">{q.prompt}</p>
      <div className="options">
        {q.options.map((option, index) => (
          <button key={index} type="button" className={optionClass(index)} onClick={() => choose(index)}
            disabled={!!result || attempt.isPending}>
            <span className="letter">{LETTERS[index]}</span> <span className="fr">{option}</span>
          </button>
        ))}
      </div>
      {(mode === 'practice' || mode === 'exam') && (
        <BookmarkControl
          key={`${q.id}-${q.bookmarked ? '1' : '0'}-${q.bookmark_note ?? ''}`}
          questionId={q.id}
          initialBookmarked={Boolean(q.bookmarked)}
          initialNote={q.bookmark_note ?? ''}
        />
      )}
      {mode === 'practice' && !result && (
        <p className="hint key-hint">
          Phím tắt: <kbd className="kbd">1–4</kbd> hoặc <kbd className="kbd">A–D</kbd> chọn đáp án
          {q.section === 'listening' ? <>, <kbd className="kbd">R</kbd> nghe lại</> : null}.
        </p>
      )}
      {attempt.error && <p className="error">{attempt.error.message}</p>}

      {result && (
        <section className={`feedback ${result.correct ? 'ok' : 'bad'}`} aria-live="polite">
          <h3 className="feedback-title">
            {result.correct ? <IconCheckCircle size={20} className="draw" /> : <IconXCircle size={20} className="draw" />}
            <span>{result.correct ? 'Đúng rồi' : 'Chưa đúng'}</span>
          </h3>
          <p>{result.explanation_vi}</p>
          {result.evidence && (
            <blockquote className="evidence"><span className="fr">{result.evidence}</span></blockquote>
          )}
          {result.transcript && (
            <div className="transcript fr">
              {result.transcript.map((turn, i) => (
                <div key={i} className="transcript-turn">
                  <span className="speaker">{String(turn.voice).startsWith('f') ? 'Nữ' : 'Nam'}</span>{' '}
                  <ClickableText as="span" className="fr" text={String(turn.text)} />
                </div>
              ))}
            </div>
          )}
          {result.grammar_note_id && (
            <>
              <button type="button" className="link" onClick={() => setShowNote((s) => !s)}>
                {showNote ? 'Ẩn ghi chú ngữ pháp' : 'Xem ghi chú ngữ pháp'}
              </button>
              {showNote && <GrammarNote id={result.grammar_note_id} />}
            </>
          )}
          <div className="actions">
            <button type="button" onClick={onNext} autoFocus>Câu tiếp</button>
          </div>
          <FlagQuestion questionId={q.id} />
        </section>
      )}
    </div>
  )

  if (q.passage) {
    return (
      <article className="question has-passage">
        <div className="question-reading">
          <section className="passage">
            <h2 className="fr">{q.passage.title}</h2>
            <ClickableText text={q.passage.text} />
            {q.passage.source && (
              <p className="hint credit">
                Phỏng theo <a href={q.passage.source.url} target="_blank" rel="noreferrer">{q.passage.source.name}</a>
                {q.passage.source.author && ` (${q.passage.source.author})`}, {licenceInfo(q.passage.source.licence).name}
              </p>
            )}
          </section>
        </div>
        {workPane}
      </article>
    )
  }

  return (
    <article className="question">
      {workPane}
    </article>
  )
}
