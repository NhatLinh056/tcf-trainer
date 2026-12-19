import type { Mark } from '../api/types'

/** The learner's own words marked right or wrong, without showing the expected words. */
export default function MarksView({ marks }: { marks: Mark[] }) {
  return (
    <p className="diff fr" aria-label="Từ đúng và sai">
      {marks.map((m, i) => {
        const gap = i > 0 ? ' ' : ''
        switch (m.status) {
          case 'correct':
            return <span key={i}>{gap}<span className="tok correct">{m.typed}</span></span>
          case 'wrong':
            return <span key={i}>{gap}<span className="tok wrong" title="Từ này sai"><s>{m.typed}</s></span></span>
          case 'missing':
            return <span key={i}>{gap}<span className="tok gap" title="Thiếu một từ">＿</span></span>
          default:
            return <span key={i}>{gap}<s className="tok extra" title="Từ thừa">{m.typed}</s></span>
        }
      })}
    </p>
  )
}
