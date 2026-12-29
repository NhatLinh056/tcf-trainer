interface Mention { fr: string; vi: string }

/** The short remark a French teacher writes beside the mark. */
function mention(pct: number, passed?: boolean): Mention {
  if (passed === false) return pct >= 60 ? { fr: 'Presque !', vi: 'gần được rồi' } : { fr: 'À revoir', vi: 'cần xem lại' }
  if (pct >= 90) return { fr: 'Excellent !', vi: 'xuất sắc' }
  if (pct >= 80) return { fr: 'Très bien', vi: 'rất tốt' }
  if (pct >= 65) return { fr: 'Bien', vi: 'tốt' }
  if (pct >= 50) return { fr: 'Assez bien', vi: 'khá' }
  return { fr: 'À revoir', vi: 'cần xem lại' }
}

/** A finished piece of work, marked in red pen: the score is circled, then the remark is written. */
export default function TeacherMark({ correct, total, passed }: {
  correct: number; total: number; passed?: boolean
}) {
  const { fr, vi } = mention((correct / total) * 100, passed)
  return (
    <div className="teacher-mark">
      <span className="teacher-score" aria-hidden="true">
        <span>{correct}/{total}</span>
        <svg viewBox="0 0 120 72" width="120" height="72" fill="none">
          <path
            pathLength={1}
            d="M88 9C62 1 22 6 9 27c-11 19 10 37 46 39 34 2 58-11 57-31C111 16 84 5 47 10"
          />
        </svg>
      </span>
      <span className="teacher-remark">
        <span lang="fr">{fr}</span>
        <span className="hint">{vi}</span>
      </span>
    </div>
  )
}
