import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { api, unwrap } from '../api/client'
import type { AttemptResult, Question } from '../api/types'
import { localDay } from '../lib/today'
import AudioPlayer from './AudioPlayer'
import ClickableText from './ClickableText'
import { IconBookmark } from './Icons'
import { useToast } from './Toast'

const LETTERS = ['A', 'B', 'C', 'D']

/** One answered question, kept by a test page to review once the test is over. */
export interface Reviewed {
  question: Question
  chosen: number
  result: AttemptResult
}

function speaker(voice: unknown): string {
  return String(voice).startsWith('f') ? 'Nữ' : 'Nam'
}

function ReviewBookmarkButton({
  questionId,
  initialSaved,
}: {
  questionId: string
  initialSaved: boolean
}) {
  const qc = useQueryClient()
  const { showToast } = useToast()
  const [saved, setSaved] = useState(initialSaved)

  const upsert = useMutation({
    mutationFn: () => unwrap(api.PUT('/api/questions/{question_id}/bookmark', {
      params: { path: { question_id: questionId } },
      body: { note: '', day: localDay() },
    })),
    onSuccess: () => {
      setSaved(true)
      showToast('Đã lưu câu', 'ok')
      void qc.invalidateQueries({ queryKey: ['bookmarks'] })
      void qc.invalidateQueries({ queryKey: ['question', questionId] })
    },
  })

  const remove = useMutation({
    mutationFn: () => unwrap(api.DELETE('/api/questions/{question_id}/bookmark', {
      params: { path: { question_id: questionId } },
    })),
    onSuccess: () => {
      setSaved(false)
      showToast('Đã bỏ lưu câu', 'info')
      void qc.invalidateQueries({ queryKey: ['bookmarks'] })
      void qc.invalidateQueries({ queryKey: ['question', questionId] })
    },
  })

  const pending = upsert.isPending || remove.isPending

  return (
    <button
      type="button"
      className={saved ? 'bookmark-btn active review-bookmark' : 'bookmark-btn review-bookmark'}
      aria-pressed={saved}
      disabled={pending}
      onClick={() => (saved ? remove.mutate() : upsert.mutate())}
    >
      <IconBookmark size={13} filled={saved} />
      <span>{saved ? 'Đã lưu' : 'Lưu câu'}</span>
    </button>
  )
}

/** Every answered question of a test: the right answer, the learner's choice, the explanation
 *  and, for listening, the audio (replayable) with its script. */
export default function ReviewList({ items }: { items: Reviewed[] }) {
  const [filter, setFilter] = useState<'all' | 'wrong'>('all')
  if (items.length === 0) return null

  const wrongCount = items.filter((item) => !item.result.correct).length
  const indexed = items.map((entry, idx) => ({ entry, idx }))
  const visible = filter === 'wrong'
    ? indexed.filter(({ entry }) => !entry.result.correct)
    : indexed

  function jumpTo(idx: number) {
    if (filter === 'wrong' && items[idx]?.result.correct) {
      setFilter('all')
      requestAnimationFrame(() => {
        document.getElementById(`review-item-${idx}`)?.scrollIntoView({ behavior: 'smooth', block: 'center' })
      })
      return
    }
    document.getElementById(`review-item-${idx}`)?.scrollIntoView({ behavior: 'smooth', block: 'center' })
  }

  return (
    <section className="review">
      <div className="review-head">
        <h2>Xem lại đáp án</h2>
        <div className="format-bar" role="group" aria-label="Lọc câu xem lại">
          <button
            type="button"
            className={filter === 'all' ? 'chip active' : 'chip'}
            aria-pressed={filter === 'all'}
            onClick={() => setFilter('all')}
          >
            Tất cả ({items.length})
          </button>
          <button
            type="button"
            className={filter === 'wrong' ? 'chip active' : 'chip'}
            aria-pressed={filter === 'wrong'}
            onClick={() => setFilter('wrong')}
          >
            Chỉ câu sai ({wrongCount})
          </button>
        </div>
      </div>

      {items.length > 1 && (
        <div className="review-jump" role="navigation" aria-label="Nhảy nhanh tới câu">
          {items.map((item, idx) => (
            <button
              key={item.question.id}
              type="button"
              className={`review-pill ${item.result.correct ? 'ok' : 'bad'}`}
              aria-label={`Câu ${idx + 1} (${item.result.correct ? 'đúng' : 'sai'})`}
              onClick={() => jumpTo(idx)}
            >
              {idx + 1}
            </button>
          ))}
        </div>
      )}

      {visible.length === 0 ? (
        <p className="muted">Bạn làm đúng hết, không có câu sai nào.</p>
      ) : (
        <ol className="review-list">
          {visible.map(({ entry: { question: q, chosen, result }, idx }) => (
            <li
              key={q.id}
              id={`review-item-${idx}`}
              value={idx + 1}
              className={`review-item ${result.correct ? 'ok' : 'bad'}`}
            >
              <div className="review-item-top">
                {q.passage ? <p className="muted fr mb-0">{q.passage.title}</p> : <span />}
                <ReviewBookmarkButton questionId={q.id} initialSaved={Boolean(q.bookmarked)} />
              </div>
              {q.section === 'listening' && <AudioPlayer src={q.audio_url} mode="practice" />}
              <p className="prompt fr">{q.prompt}</p>
              <ul className="review-options">
                {q.options.map((option, i) => (
                  <li key={i} className={i === result.answer ? 'right' : i === chosen ? 'wrong' : ''}>
                    <span className="letter">{LETTERS[i]}</span> <span className="fr">{option}</span>
                  </li>
                ))}
              </ul>
              <p>{result.explanation_vi}</p>
              {result.evidence && (
                <blockquote className="evidence"><span className="fr">{result.evidence}</span></blockquote>
              )}
              {result.transcript && (
                <div className="transcript fr">
                  {result.transcript.map((turn, i) => (
                    <div key={i} className="transcript-turn">
                      <span className="speaker">{speaker(turn.voice)}</span>{' '}
                      <ClickableText as="span" className="fr" text={String(turn.text)} />
                    </div>
                  ))}
                </div>
              )}
            </li>
          ))}
        </ol>
      )}
    </section>
  )
}
