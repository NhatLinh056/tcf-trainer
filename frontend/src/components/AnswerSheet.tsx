const LETTERS = ['A', 'B', 'C', 'D']

export interface SheetAnswer {
  chosen: number
  correct: boolean
}

/** The learner's own TCF answer sheet: one line per question, the chosen box inked in.
 *  A column beside the question on wide screens, a strip above it on small ones. */
export default function AnswerSheet({ total, skipped, at, answers }: {
  total: number
  skipped: number // answered earlier today, on another visit
  at: number // the question on the page; while its correction is read, nothing else is current
  answers: SheetAnswer[]
}) {
  return (
    <ol className="sheet" aria-label="Phiếu trả lời">
      {Array.from({ length: total }, (_, i) => {
        const answer = answers[i - skipped]
        const before = i < skipped
        const current = i === at && !answer
        const state = before ? 'before' : answer ? (answer.correct ? 'ok' : 'bad') : current ? 'current' : ''
        const said = before ? 'đã làm trước đó'
          : answer ? `${LETTERS[answer.chosen]}, ${answer.correct ? 'đúng' : 'sai'}`
            : current ? 'đang làm' : 'chưa làm'
        return (
          <li key={i} className={state} aria-label={`Câu ${i + 1}: ${said}`} aria-current={current ? 'step' : undefined}>
            <span aria-hidden="true">{i + 1}</span>
            {LETTERS.map((l, n) => (
              <i key={l} data-letter={l} className={answer?.chosen === n ? 'on' : undefined} aria-hidden="true" />
            ))}
          </li>
        )
      })}
    </ol>
  )
}
