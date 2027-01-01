import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, unwrap } from '../api/client'
import { usePath, useProfile, useStats, useToday } from '../api/hooks'
import { type PlanTask, SECTION_NAMES, formName, themeName } from '../api/types'
import { IconArrowRight, IconCheck, IconFlame } from '../components/Icons'
import PageSkeleton from '../components/Skeleton'
import SkillMark from '../components/SkillMark'
import { skillOf } from '../lib/skills'
import { frenchDate, localDay } from '../lib/today'

const ROUTES: Record<PlanTask['kind'], string> = {
  lesson: '/knowledge', vocab_review: '/vocab', vocab_new: '/vocab?tab=new', listening: '/practice/listening',
  dictation: '/dictation', structures: '/practice/structures', reading: '/practice/reading',
  mistakes: '/mistakes?today=1', checkpoint: '/path',
}

function routeFor(task: PlanTask): string {
  if (task.kind === 'lesson' && task.item_ids.length > 0) {
    return `/knowledge/${task.remaining_ids?.[0] ?? task.item_ids[0]}`
  }
  if (task.kind === 'checkpoint') return `/path/${task.item_ids[0]}/checkpoint`
  return ROUTES[task.kind]
}

function CurrentUnit() {
  const path = usePath()
  const unit = path.data?.units.find((u) => u.status === 'current')
  if (!path.data || !unit) return null
  return (
    <section className="side-block">
      <h2>Lộ trình</h2>
      <p className="muted">Unit đang học ({unit.level}, {themeName(unit.theme)})</p>
      <p className="unit-title">{unit.title_vi}</p>
      {path.data.pace.warning && <p className="notice">{path.data.pace.warning}</p>}
      <Link to="/path">Xem lộ trình</Link>
    </section>
  )
}

function ExamSuggestion({ form, daysLeft }: { form: string; daysLeft: number | null }) {
  const sprint = daysLeft !== null && daysLeft <= 28
  return (
    <section className="side-block">
      <h2>Đến lúc thi thử</h2>
      <p className="unit-title">{formName(form)}</p>
      <p className="muted">
        {sprint
          ? 'Bốn tuần cuối nên làm mỗi tuần một đề, khoảng 85 phút.'
          : 'Mỗi tháng làm một đề để biết mình đang ở đâu, khoảng 85 phút.'}
      </p>
      <Link to="/exam">Mở trang thi thử</Link>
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
      <h2>Nghe ngoài</h2>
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
        <button type="submit" disabled={!valid || log.isPending} aria-busy={log.isPending}>Ghi lại</button>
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
        const pct = row.accuracy_14d === null ? 0 : Math.round(row.accuracy_14d * 100)
        return (
          <div key={s} data-skill={s}>
            <dt>
              <SkillMark kind={s} size="sm" />
              <span>{SECTION_NAMES[s]}</span>
              <span className="level-tag">{row.level}</span>
            </dt>
            <dd>
              <strong>{row.accuracy_14d === null ? '—' : `${pct}%`}</strong>
              <span className="meter" aria-hidden="true">
                <span style={{ width: `${pct}%` }} />
              </span>
              <span className="muted">
                {row.accuracy_14d === null ? 'chưa làm bài' : 'đúng trong 14 ngày qua'}
              </span>
            </dd>
          </div>
        )
      })}
    </dl>
  )
}

/** The page is "written" the first time it opens, not on every return to it. */
let opened = false
/** Finished tasks already ticked, so the red tick is drawn only when a task has just been completed. */
const ticked = new Set<string>()

export default function Today() {
  const [opening] = useState(() => !opened)
  const qc = useQueryClient()
  const day = localDay()
  const today = useToday()
  const minutes = useProfile().data?.daily_minutes
  const regenerate = useMutation({
    mutationFn: async () =>
      (await unwrap(api.POST('/api/today/regenerate', { body: { day } }))) as unknown as typeof today.data,
    onSuccess: (next) => {
      if (next) qc.setQueryData(['today', day], next)
      void qc.invalidateQueries({ queryKey: ['today'] })
    },
  })

  const [seen] = useState(() => new Set(ticked))

  useEffect(() => {
    if (!today.data) return
    opened = true
    for (const t of today.data.tasks) if (t.done >= t.planned) ticked.add(day + t.kind)
  }, [today.data, day])

  if (today.isError) return <p className="error">{today.error.message}</p>
  if (!today.data) return <PageSkeleton lines={5} />
  const { days_left, streak, tasks, thin_sections } = today.data
  const visible = tasks.filter((t) => t.planned > 0)
  const doneTotal = visible.reduce((sum, t) => sum + Math.min(t.done, t.planned), 0)
  const plannedTotal = visible.reduce((sum, t) => sum + t.planned, 0)
  const overallPct = plannedTotal > 0 ? Math.round((doneTotal / plannedTotal) * 100) : 0
  const allDone = visible.length > 0 && visible.every((t) => t.done >= t.planned)
  const minutesLeft = visible.reduce((sum, t) => sum + (t.minutes ?? 0), 0)
  const nextTask = visible.find((t) => t.done < t.planned)

  return (
    <div className={opening ? 'today opening' : 'today'}>
      <section className="today-page">
        <header className="today-head">
          <p className="today-date" lang="fr">{frenchDate(day)}</p>
          {allDone && <p className="today-seen" lang="fr" aria-hidden="true">Vu, très bien !</p>}
          <h1 className="today-title">{days_left === null ? 'Hôm nay' : `Còn ${days_left} ngày đến kỳ thi`}</h1>
        </header>

        <div className="today-start">
          {allDone && <p>Xong hết bài hôm nay. Muốn luyện thêm thì chọn một phần trong mục Luyện.</p>}
          {plannedTotal > 0 && (
            <div className="today-overall">
              <div className="today-overall-meta">
                <span>Tiến độ hôm nay</span>
                <strong className="num">{doneTotal}/{plannedTotal} ({overallPct}%)</strong>
              </div>
              <span className="meter" aria-hidden="true">
                <span style={{ width: `${overallPct}%` }} />
              </span>
            </div>
          )}
          <div className="actions">
            {nextTask && (
              <Link className="button button-icon" to={routeFor(nextTask)}>
                <span>Tiếp tục học</span>
                <IconArrowRight size={16} />
              </Link>
            )}
            {visible.length > 0 && !allDone && (
              <button
                type="button"
                className="secondary"
                disabled={regenerate.isPending} aria-busy={regenerate.isPending}
                onClick={() => regenerate.mutate()}
              >
                {regenerate.isPending ? 'Đang đổi…' : 'Đổi bài mới'}
              </button>
            )}
            {streak > 0 && (
              <span className="streak">
                <IconFlame size={16} />
                {streak} ngày liên tiếp
              </span>
            )}
          </div>
          {minutes && (
            <p className="muted today-minutes">{minutesLeft > 0 && minutesLeft < minutes ? `Còn khoảng ${minutesLeft} phút trong lịch ${minutes} phút hôm nay. ` : `Lịch học ${minutes} phút mỗi ngày. `}<Link to="/settings">Đổi số phút</Link></p>
          )}
          {regenerate.error && <p role="alert" className="error">{regenerate.error.message}</p>}
        </div>

        <h2 className="sr-only">Bài học hôm nay</h2>
        <ol className="tasks">
          {visible.map((task) => {
            const complete = task.done >= task.planned
            return (
              <li
                key={task.kind}
                data-skill={skillOf(task.kind)}
                className={complete ? 'complete' : task === nextTask ? 'next' : undefined}
              >
                <Link to={routeFor(task)}>
                  <span className="task-margin">
                    {complete ? <IconCheck size={24} className={seen.has(day + task.kind) ? 'task-tick' : 'task-tick draw'} /> : <SkillMark kind={task.kind} />}
                  </span>
                  <span className="task-title"><span className="task-name">{task.title_vi}</span></span>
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
          <p className="notice">Chưa có bài nào cho hôm nay. Hãy kiểm tra lại cài đặt hoặc chọn một phần trong mục Luyện.</p>
        )}
        {thin_sections.length > 0 && (
          <p className="notice">
            Bộ đề còn ít bài ở trình độ mục tiêu cho phần: {thin_sections.map((s) => SECTION_NAMES[s]).join(', ')}.
          </p>
        )}
      </section>

      <div className="today-side">
        {today.data.exam_suggestion && <ExamSuggestion form={today.data.exam_suggestion} daysLeft={days_left} />}
        <CurrentUnit />
        <section className="side-block">
          <h2>Trình độ ước tính</h2>
          <Stats />
        </section>
        <section className="side-block">
          <OutsideListening todayMinutes={today.data.external_listening_minutes ?? 0} />
        </section>
      </div>
    </div>
  )
}
