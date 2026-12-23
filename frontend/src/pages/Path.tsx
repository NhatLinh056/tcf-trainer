import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { api, unwrap } from '../api/client'
import { usePath } from '../api/hooks'
import { themeName } from '../api/types'
import { IconCheck, IconLock } from '../components/Icons'
import PageSkeleton from '../components/Skeleton'

const STATUS: Record<string, string> = {
  done: 'Đã xong', current: 'Đang học', locked: 'Chưa mở', skippable: 'Có thể bỏ qua',
}

export default function Path() {
  const path = usePath()
  const notes = useQuery({ queryKey: ['grammar-notes'], queryFn: () => unwrap(api.GET('/api/grammar-notes')) })

  if (path.error) return <p className="error">{path.error.message}</p>
  if (!path.data) return <PageSkeleton lines={6} />
  const { start_level, target_level, units, pace } = path.data
  const titles = new Map((notes.data ?? []).map((n) => [n.id, n.title]))
  const levels = [...new Set(units.map((u) => u.level))]

  return (
    <>
      <h1>Lộ trình</h1>
      <p className="page-intro">
        Bắt đầu từ {start_level} (theo phần bạn yếu nhất), mục tiêu {target_level}. Mỗi unit gồm bài
        học ngữ pháp, bài luyện theo chủ đề và một bài kiểm tra 10 câu: đạt 80% thì qua unit.
      </p>
      {pace.warning ? (
        <p className="notice">{pace.warning}</p>
      ) : pace.per_week !== null ? (
        <p className="muted">Còn {pace.units_left} unit, khoảng {pace.per_week} unit mỗi tuần trước 4 tuần thi thử.</p>
      ) : (
        <p className="muted">Còn {pace.units_left} unit. Đặt ngày thi trong Cài đặt để xem nhịp học cần thiết.</p>
      )}
      {units.length === 0 && <p className="notice">Chưa có lộ trình học nào được tải.</p>}

      {levels.map((level) => {
        const levelUnits = units.filter((u) => u.level === level)
        const doneCount = levelUnits.filter((u) => u.status === 'done').length
        return (
          <section key={level}>
            <div className="level-heading-row">
              <h2 className="level-heading">{level}</h2>
              <span className="muted num">{doneCount}/{levelUnits.length} unit đã xong</span>
            </div>
            <ol className="units units-timeline">
              {levelUnits.map((u) => (
                <li key={u.id} className={`unit ${u.status}`}>
                  <span className="timeline-node" aria-hidden="true">
                    {u.status === 'done' && <IconCheck size={12} />}
                    {u.status === 'locked' && <IconLock size={11} />}
                    {u.status === 'current' && <span className="timeline-dot" />}
                  </span>
                  <div className="unit-body">
                    <div className="unit-head">
                      <span className="unit-title">{u.title_vi}</span>
                      <span className="unit-status">
                        {STATUS[u.status]}
                        {u.status === 'done' && u.best_score !== null ? `, ${Math.round(u.best_score * 100)}%` : ''}
                      </span>
                    </div>
                    <p className="muted">{themeName(u.theme)}</p>
                    {(u.status === 'current' || u.status === 'skippable') && (
                      <div className="actions">
                        {u.status === 'current' && u.grammar_note_ids.map((id) => (
                          <Link key={id} className="button secondary" to={`/knowledge/${id}`}>{titles.get(id) ?? id}</Link>
                        ))}
                        <Link className="button" to={`/path/${u.id}/checkpoint`}>
                          {u.status === 'current' ? 'Làm bài kiểm tra' : 'Kiểm tra để bỏ qua'}
                        </Link>
                      </div>
                    )}
                  </div>
                </li>
              ))}
            </ol>
          </section>
        )
      })}
    </>
  )
}
