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
  const current = units.find((u) => u.status === 'current')

  const doneAll = units.filter((u) => u.status === 'done').length
  // Older servers do not send `ready`; then nothing is said about it.
  const ready = (current as { ready?: boolean } | undefined)?.ready

  return (
    <div className="wide path-layout">
      <header className="path-head">
        <h1>Lộ trình</h1>
        <p className="page-intro">
          Bắt đầu từ {start_level} (theo phần bạn yếu nhất), mục tiêu {target_level}. Mỗi unit gồm bài
          học ngữ pháp, bài luyện theo chủ đề và một bài kiểm tra 10 câu: đạt 80% thì qua unit.
        </p>
      </header>

      <aside className="path-now">
        {current && (
          <section className="unit-now">
            <p className="muted">Unit đang học ({current.level}, {themeName(current.theme)})</p>
            <h2 className="unit-title">{current.title_vi}</h2>
            <ol className="unit-steps">
              {current.grammar_note_ids.map((id) => (
                <li key={id}><span>Học bài</span><Link className="fr" to={`/knowledge/${id}`}>{titles.get(id) ?? id}</Link></li>
              ))}
              <li>
                <span>Luyện chủ đề</span>
                <span>
                  <Link to={`/practice/listening?topic=${encodeURIComponent(current.theme)}&level=${current.level}`}>Nghe</Link>
                  {' và '}
                  <Link to={`/practice/reading?topic=${encodeURIComponent(current.theme)}&level=${current.level}`}>Đọc</Link>
                </span>
              </li>
              <li><span>Qua unit</span><span>Đúng 8 trên 10 câu</span></li>
            </ol>
            {ready !== undefined && (
              <p className={ready ? 'unit-ready' : 'muted'}>
                {ready ? 'Bạn đã sẵn sàng làm bài kiểm tra.' : 'Luyện thêm ngữ pháp của unit này trước khi kiểm tra.'}
              </p>
            )}
            <Link className={ready === false ? 'button secondary' : 'button'} to={`/path/${current.id}/checkpoint`}>Làm bài kiểm tra</Link>
          </section>
        )}
        <section className="path-pace">
          <p className="path-total"><strong className="num">{doneAll}/{units.length}</strong> unit đã xong</p>
          {pace.warning ? (
            <p className="notice">{pace.warning}</p>
          ) : pace.per_week !== null ? (
            <p className="muted">
              Còn {pace.units_left} unit, khoảng {Math.ceil(pace.per_week)} unit mỗi tuần trước 4 tuần thi thử.
              Với số phút học hiện tại, bạn cần khoảng {pace.weeks_needed} tuần.
            </p>
          ) : (
            <p className="muted">Còn {pace.units_left} unit, khoảng {pace.weeks_needed} tuần với số phút học hiện tại. Đặt ngày thi trong Cài đặt để xem nhịp học cần thiết.</p>
          )}
        </section>
      </aside>

      <div className="path-levels">
        {units.length === 0 && <p className="notice">Chưa có lộ trình học nào được tải.</p>}

        {levels.map((level) => {
          const levelUnits = units.filter((u) => u.level === level)
          const doneCount = levelUnits.filter((u) => u.status === 'done').length
          const skippable = levelUnits.filter((u) => u.status === 'skippable').length
          return (
            <details key={level} className="path-level" open={level === current?.level}>
              <summary>
                <h2 className="level-heading">{level}</h2>
                <span className="meter" aria-hidden="true">
                  <span style={{ width: `${(doneCount / levelUnits.length) * 100}%` }} />
                </span>
                <span className="muted num">
                  {doneCount}/{levelUnits.length} unit đã xong{skippable > 0 && `, ${skippable} có thể bỏ qua`}
                </span>
              </summary>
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
                      <div className="unit-foot">
                        <span className="muted">{themeName(u.theme)}</span>
                        {u.status === 'skippable' && (
                          <Link className="button secondary small" to={`/path/${u.id}/checkpoint`}>Kiểm tra để bỏ qua</Link>
                        )}
                      </div>
                    </div>
                  </li>
                ))}
              </ol>
            </details>
          )
        })}
      </div>
    </div>
  )
}
