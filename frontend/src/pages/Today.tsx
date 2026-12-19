import { Link } from 'react-router-dom'
import { useStats, useToday } from '../api/hooks'
import { type PlanTask, SECTION_NAMES } from '../api/types'

const ROUTES: Record<PlanTask['kind'], string> = {
  lesson: '/knowledge', vocab_review: '/vocab', vocab_new: '/vocab', listening: '/practice/listening',
  dictation: '/dictation', structures: '/practice/structures', reading: '/practice/reading',
}

function Stats() {
  const stats = useStats()
  if (!stats.data) return null
  return (
    <dl className="stats">
      {(['listening', 'structures', 'reading'] as const).map((s) => {
        const row = stats.data[s]
        return (
          <div key={s}>
            <dt>{SECTION_NAMES[s]}</dt>
            <dd>
              <strong>{row.level}</strong>{' '}
              <span className="muted">
                {row.accuracy_14d === null ? 'chưa làm bài' : `${Math.round(row.accuracy_14d * 100)}% đúng, 14 ngày qua`}
              </span>
            </dd>
          </div>
        )
      })}
    </dl>
  )
}

export default function Today() {
  const today = useToday()
  if (today.isError) return <p className="error">{today.error.message}</p>
  if (!today.data) return <p className="muted">Đang tải…</p>
  const { days_left, streak, tasks, thin_sections } = today.data
  const visible = tasks.filter((t) => t.planned > 0)
  const allDone = visible.length > 0 && visible.every((t) => t.done >= t.planned)

  return (
    <>
      <h1 className="today-title">{days_left === null ? 'Hôm nay' : `Còn ${days_left} ngày đến kỳ thi`}</h1>
      <p className="page-intro">
        {streak > 0 ? `Bạn đã học ${streak} ngày liên tiếp. ` : ''}
        {allDone ? 'Xong hết bài hôm nay. Muốn luyện thêm thì chọn một phần bên dưới.' : 'Bài học hôm nay:'}
      </p>

      <ol className="tasks">
        {visible.map((task) => {
          const complete = task.done >= task.planned
          return (
            <li key={task.kind} className={complete ? 'complete' : undefined}>
              <Link to={ROUTES[task.kind]}>
                <span className="task-title">{task.title_vi}</span>
                <span className="task-count">{task.done}/{task.planned}</span>
                <span className="task-bar" aria-hidden="true">
                  <span style={{ width: `${Math.min(100, (task.done / task.planned) * 100)}%` }} />
                </span>
              </Link>
            </li>
          )
        })}
      </ol>
      {visible.length === 0 && (
        <p className="notice">Chưa có bài nào cho hôm nay. Có thể bộ đề chưa được nhập: chạy scripts/import.ps1.</p>
      )}
      {thin_sections.length > 0 && (
        <p className="notice">
          Bộ đề còn ít bài ở trình độ mục tiêu cho phần: {thin_sections.map((s) => SECTION_NAMES[s]).join(', ')}.
        </p>
      )}

      <h2 className="section-gap">Trình độ ước tính</h2>
      <Stats />

      <h2 className="section-gap">Nghe thêm giọng thật</h2>
      <p className="page-intro">
        Đề TCF có nhiều giọng (Pháp, Canada, Bỉ…). Nghe thêm bản tin và bài học có giọng người thật:
      </p>
      <ul className="links">
        <li><a href="https://francaisfacile.rfi.fr/" target="_blank" rel="noreferrer">RFI Français facile</a></li>
        <li><a href="https://apprendre.tv5monde.com/" target="_blank" rel="noreferrer">TV5Monde Apprendre le français</a></li>
      </ul>
    </>
  )
}
