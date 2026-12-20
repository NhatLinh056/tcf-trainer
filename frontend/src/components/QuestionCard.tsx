import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { api, unwrap } from '../api/client'
import type { AttemptResult } from '../api/types'
import { licenceInfo } from '../lib/licence'
import { localDay } from '../lib/today'
import AudioPlayer from './AudioPlayer'
import ClickableText from './ClickableText'
import type { Reviewed } from './ReviewList'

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
      <button type="submit" className="secondary" disabled={!reason.trim() || flag.isPending}>Gửi báo lỗi</button>
      {flag.error && <p className="error">{flag.error.message}</p>}
    </form>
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
      <div className="note-body">{note.data.body_md}</div>
    </div>
  )
}

export default function QuestionCard({ questionId, sessionId, deadline, mode, onNext, onAnswered }: Props) {
  const qc = useQueryClient()
  const [chosen, setChosen] = useState<number | null>(null)
  const [result, setResult] = useState<AttemptResult | null>(null)
  const [showNote, setShowNote] = useState(false)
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

  if (question.isError) return <p className="error">{question.error.message}</p>
  if (!question.data) return <p className="muted">Đang tải câu hỏi…</p>
  const q = question.data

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

  return (
    <article className="question">
      {q.passage && (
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
      )}
      {q.section === 'listening' && (
        <AudioPlayer key={q.id} src={q.audio_url}
          mode={mode === 'practice' || result ? 'practice' : 'exam'} />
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
      {attempt.error && <p className="error">{attempt.error.message}</p>}

      {result && (
        <section className={`feedback ${result.correct ? 'ok' : 'bad'}`} aria-live="polite">
          <h3>{result.correct ? 'Đúng rồi' : 'Chưa đúng'}</h3>
          <p>{result.explanation_vi}</p>
          {result.evidence && (
            <blockquote className="evidence"><span className="fr">{result.evidence}</span></blockquote>
          )}
          {result.transcript && (
            <div className="transcript fr">
              {result.transcript.map((turn, i) => (
                <p key={i}><span className="speaker">{String(turn.voice).startsWith('f') ? 'Nữ' : 'Nam'}</span> {String(turn.text)}</p>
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
    </article>
  )
}
