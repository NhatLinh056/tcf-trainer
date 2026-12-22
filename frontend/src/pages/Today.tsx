import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api, unwrap } from '../api/client'
import { usePath, useStats, useToday } from '../api/hooks'
import { type PlanTask, SECTION_NAMES, themeName } from '../api/types'
import { localDay } from '../lib/today'

const ROUTES: Record<PlanTask['kind'], string> = {
  lesson: '/knowledge', vocab_review: '/vocab', vocab_new: '/vocab?tab=new', listening: '/practice/listening',
  dictation: '/dictation', structures: '/practice/structures', reading: '/practice/reading',
}

function routeFor(task: PlanTask): string {
  if (task.kind === 'lesson' && task.item_ids.length > 0) {
    return `/knowledge/${task.remaining_ids?.[0] ?? task.item_ids[0]}`
  }
  return ROUTES[task.kind]
}

function CurrentUnit() {
  const path = usePath()
  const unit = path.data?.units.find((u) => u.status === 'current')
  if (!path.data || !unit) return null
  return (
    <section className="unit-card">
      <p className="muted">Unit đang học ({unit.level}, {themeName(unit.theme)})</p>
      <p className="unit-title">{unit.title_vi}</p>
      {path.data.pace.warning && <p className="notice">{path.data.pace.warning}</p>}
      <Link to="/path">Xem lộ trình</Link>
    </section>
  )
}

const OUTSIDE = [
  { source: 'RFI', label: 'RFI Français facile', url: 'https://francaisfacile.rfi.fr/' },
  { source: 'TV5Monde', label: 'TV5Monde Apprendre le français', url: 'https://apprendre.tv5monde.com/' },
]

function OutsideListening({ todayMinutes }: { todayMinutes: number }) {
  const qc = useQueryClient()
  const [minutes, setMinutes] = useState('15')
  const [source, setSource] = useState(OUTSIDE[0].source)
  const log = useMutation({
    mutationFn: (logged: number) => unwrap(api.POST('/api/external-listening', {
      body: { day: localDay(), minutes: logged, source },
    })),
    onSuccess: () => {
      for (const key of ['today', 'stats']) void qc.invalidateQueries({ queryKey: [key] })
    },
  })
  const valid = Number(minutes) >= 1 && Number(minutes) <= 300
  return (
    <>
      <h2 className="section-gap">Nghe ngoài</h2>
      <p className="page-intro">
        Đề TCF có nhiều giọng (Pháp, Canada, Bỉ…). Nghe thêm bản tin và bài học có giọng người thật,
        rồi ghi lại số phút đã nghe:
      </p>
      {todayMinutes > 0 && (
        <p className="muted">Hôm nay đã ghi {todayMinutes} phút nghe ngoài.</p>
      )}
      <ul className="links">
        {OUTSIDE.map((o) => (
          <li key={o.source}><a href={o.url} target="_blank" rel="noreferrer">{o.label}</a></li>
        ))}
      </ul>
      <form className="inline-form" onSubmit={(e) => { e.preventDefault(); if (valid) log.mutate(Number(minutes)) }}>
        <label>
          Số phút
          <input type="number" min={1} max={300} value={minutes} onChange={(e) => setMinutes(e.target.value)} />
        </label>
        <label>
          Nguồn
          <select value={source} onChange={(e) => setSource(e.target.value)}>
            {OUTSIDE.map((o) => <option key={o.source} value={o.source}>{o.source}</option>)}
            <option value="Khác">Khác</option>
          </select>
        </label>
        <button type="submit" disabled={!valid || log.isPending}>Ghi lại</button>
      </form>
      {log.isSuccess && <p className="muted" aria-live="polite">Đã ghi {log.variables} phút nghe.</p>}
      {log.error && <p className="error">{log.error.message}</p>}
    </>
  )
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
  const qc = useQueryClient()
  const day = localDay()
  const today = useToday()
  const regenerate = useMutation({
    mutationFn: async () =>
      (await unwrap(api.POST('/api/today/regenerate', { body: { day } }))) as unknown as typeof today.data,
    onSuccess: (next) => {
      if (next) qc.setQueryData(['today', day], next)
      void qc.invalidateQueries({ queryKey: ['today'] })
    },
  })

  if (today.isError) return <p className="error">{today.error.message}</p>
  if (!today.data) return <p className="muted">Đang tải…</p>
  const { days_left, streak, tasks, thin_sections } = today.data
  const visible = tasks.filter((t) => t.planned > 0)
  const allDone = visible.length > 0 && visible.every((t) => t.done >= t.planned)

  return (
    <>
      <h1 className="today-title">{days_left === null ? 'Hôm nay' : `Còn ${days_left} ngày đến kỳ thi`}</h1>
      <div className="today-sub">
        <p className="page-intro" style={{ margin: 0 }}>
          {streak > 0 ? `Bạn đã học ${streak} ngày liên tiếp. ` : ''}
          {allDone ? 'Xong hết bài hôm nay. Muốn luyện thêm thì chọn một phần bên dưới.' : 'Bài học hôm nay:'}
        </p>
        {visible.length > 0 && !allDone && (
          <button
            type="button"
            className="secondary small"
            disabled={regenerate.isPending}
            onClick={() => regenerate.mutate()}
          >
            {regenerate.isPending ? 'Đang đổi…' : 'Đổi bài mới'}
          </button>
        )}
      </div>
      {regenerate.error && <p role="alert" className="error">{regenerate.error.message}</p>}
      <CurrentUnit />

      <ol className="tasks">
        {visible.map((task) => {
          const complete = task.done >= task.planned
          return (
            <li key={task.kind} className={complete ? 'complete' : undefined}>
              <Link to={routeFor(task)}>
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

      <OutsideListening todayMinutes={today.data.external_listening_minutes ?? 0} />
    </>
  )
}
