import type { AttemptResult, Question } from '../api/types'
import AudioPlayer from './AudioPlayer'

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

/** Every answered question of a test: the right answer, the learner's choice, the explanation
 *  and, for listening, the audio (replayable) with its script. */
export default function ReviewList({ items }: { items: Reviewed[] }) {
  if (items.length === 0) return null
  return (
    <section className="review">
      <h2>Xem lại đáp án</h2>
      <ol className="review-list">
        {items.map(({ question: q, chosen, result }) => (
          <li key={q.id} className={`review-item ${result.correct ? 'ok' : 'bad'}`}>
            {q.passage && <p className="muted fr">{q.passage.title}</p>}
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
                  <p key={i}><span className="speaker">{speaker(turn.voice)}</span> {String(turn.text)}</p>
                ))}
              </div>
            )}
          </li>
        ))}
      </ol>
    </section>
  )
}
