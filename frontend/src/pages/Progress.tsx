import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api, unwrap } from '../api/client'
import { type EloPoint, SECTION_NAMES, themeName } from '../api/types'
import ReviewList from '../components/ReviewList'
import PageSkeleton from '../components/Skeleton'
import { skillColor } from '../lib/skills'
import { localDay } from '../lib/today'

const SERIES_COLORS: Record<string, string> = {
  listening: skillColor('listening'),
  structures: skillColor('structures'),
  reading: skillColor('reading'),
}

/** The forms put together by the app itself; the others are called by their letter. */
const FORM_NAMES: Record<string, string> = { MIX: 'Đề trộn', MINI: 'Đề ngắn' }

const CEFR_BANDS = [
  { label: 'A1', min: 100 },
  { label: 'A2', min: 200 },
  { label: 'B1', min: 300 },
  { label: 'B2', min: 400 },
  { label: 'C1', min: 500 },
  { label: 'C2', min: 600 },
]

function ratingPct(val: number): number {
  return Math.max(0, Math.min(100, ((val - 100) / 599) * 100))
}

function Accuracy({ label, correct, total, color }: {
  label: string; correct: number; total: number; color?: string
}) {
  const pct = total > 0 ? Math.round((100 * correct) / total) : 0
  return (
    <div className="progress-row">
      <span>{label}</span>
      {total > 0 ? (
        <>
          <span
            className="meter progress-meter"
            role="progressbar"
            aria-label={label}
            aria-valuenow={correct}
            aria-valuemin={0}
            aria-valuemax={total}
          >
            <span style={{ width: `${pct}%`, background: color }} />
          </span>
          <strong>{correct}/{total} · {pct}%</strong>
        </>
      ) : <span className="muted">Chưa luyện</span>}
    </div>
  )
}

const shortDate = (day: string) => day.slice(5).split('-').reverse().join('/')

function EloChart({ points, targetScore }: { points: EloPoint[]; targetScore: number }) {
  const allSections = (['listening', 'structures', 'reading'] as const).filter((s) =>
    points.some((p) => p.section === s)
  )
  const [visible, setVisible] = useState<Record<string, boolean>>({
    listening: true, structures: true, reading: true,
  })
  const [activeDay, setActiveDay] = useState<string | null>(null)

  const days = Array.from(new Set(points.map((p) => p.day))).sort()
  if (days.length < 2) return null

  const activeSections = allSections.filter((s) => visible[s] !== false)
  const width = 620
  const height = 200
  const padL = 40
  const padR = 16
  const padT = 16
  const padB = 26
  const innerW = width - padL - padR
  const innerH = height - padT - padB

  const visiblePoints = points.filter((p) => visible[p.section] !== false)
  const ratings = [...visiblePoints.map((p) => p.rating), targetScore]
  const minY = Math.max(100, Math.floor((Math.min(...ratings) - 30) / 50) * 50)
  const maxY = Math.min(699, Math.ceil((Math.max(...ratings) + 30) / 50) * 50)
  const xFor = (day: string) => padL + (days.indexOf(day) / (days.length - 1)) * innerW
  const yFor = (val: number) => padT + (1 - (val - minY) / Math.max(1, maxY - minY)) * innerH

  const targetY = yFor(targetScore)

  function toggleSection(sec: string) {
    setVisible((prev) => {
      const currentlyOn = prev[sec] !== false
      const onCount = allSections.filter((s) => prev[s] !== false).length
      if (currentlyOn && onCount <= 1) return prev
      return { ...prev, [sec]: !currentlyOn }
    })
  }

  const dayPoints = activeDay
    ? activeSections
      .map((sec) => ({ sec, pt: points.find((p) => p.section === sec && p.day === activeDay) }))
      .filter((row): row is { sec: typeof allSections[number]; pt: EloPoint } => Boolean(row.pt))
    : []

  return (
    <figure className="elo-chart" aria-label="Biểu đồ Elo theo thời gian">
      <svg
        viewBox={`0 0 ${width} ${height}`}
        role="group"
        aria-label="Xu hướng điểm Elo 3 kỹ năng"
        onMouseLeave={() => setActiveDay(null)}
      >
        <line x1={padL} x2={width - padR} y1={padT} y2={padT} stroke="var(--rule)" />
        <line x1={padL} x2={width - padR} y1={padT + innerH} y2={padT + innerH} stroke="var(--rule-strong)" />
        <line
          x1={padL}
          x2={width - padR}
          y1={targetY}
          y2={targetY}
          stroke="var(--warn)"
          strokeDasharray="5 4"
        />
        {activeDay && (
          <line
            x1={xFor(activeDay)}
            x2={xFor(activeDay)}
            y1={padT}
            y2={padT + innerH}
            stroke="var(--rule-strong)"
            strokeDasharray="3 3"
          />
        )}
        <text x={padL - 6} y={padT + 4} textAnchor="end" fontSize="10" fill="var(--ink-soft)">{maxY}</text>
        <text x={padL - 6} y={padT + innerH + 3} textAnchor="end" fontSize="10" fill="var(--ink-soft)">{minY}</text>
        <text x={width - padR} y={targetY - 4} textAnchor="end" fontSize="10" fill="var(--warn)">
          Mục tiêu {targetScore}
        </text>
        <text x={padL} y={height - 6} textAnchor="start" fontSize="10" fill="var(--ink-soft)">
          {shortDate(days[0])}
        </text>
        <text x={width - padR} y={height - 6} textAnchor="end" fontSize="10" fill="var(--ink-soft)">
          {shortDate(days[days.length - 1])}
        </text>
        {activeSections.map((sec) => {
          const pts = points
            .filter((p) => p.section === sec)
            .sort((a, b) => a.day.localeCompare(b.day))
          const d = pts.map((p) => `${xFor(p.day).toFixed(1)},${yFor(p.rating).toFixed(1)}`).join(' ')
          return (
            <g key={sec}>
              <polyline
                fill="none"
                stroke={SERIES_COLORS[sec]}
                strokeWidth="2.2"
                pathLength={1}
                className="elo-line"
                points={d}
              />
              {pts.map((p) => {
                const isActive = activeDay === p.day
                return (
                  <circle
                    key={`${sec}-${p.day}`}
                    cx={xFor(p.day)}
                    cy={yFor(p.rating)}
                    r={isActive ? 5 : 3.2}
                    fill={isActive ? 'var(--surface)' : SERIES_COLORS[sec]}
                    stroke={SERIES_COLORS[sec]}
                    strokeWidth={isActive ? 2.2 : 1}
                    className="elo-dot"
                    tabIndex={0}
                    role="button"
                    aria-label={`${SECTION_NAMES[sec]} ngày ${shortDate(p.day)}: ${Math.round(p.rating)} điểm`}
                    onMouseEnter={() => setActiveDay(p.day)}
                    onFocus={() => setActiveDay(p.day)}
                    onClick={() => setActiveDay(p.day)}
                  />
                )
              })}
            </g>
          )
        })}
      </svg>

      {activeDay && dayPoints.length > 0 && (
        <div className="elo-tooltip" aria-live="polite">
          <strong>Ngày {shortDate(activeDay)}</strong>
          {dayPoints.map(({ sec, pt }) => (
            <span key={sec} className="elo-tooltip-item">
              <i style={{ background: SERIES_COLORS[sec] }} />
              {SECTION_NAMES[sec]}: <strong className="num">{Math.round(pt.rating)}</strong>
            </span>
          ))}
        </div>
      )}

      <figcaption className="elo-legend">
        {allSections.map((sec) => {
          const on = visible[sec] !== false
          return (
            <button
              key={sec}
              type="button"
              className={on ? 'elo-toggle active' : 'elo-toggle'}
              aria-pressed={on}
              onClick={() => toggleSection(sec)}
            >
              <i style={{ background: SERIES_COLORS[sec] }} />
              <span>{SECTION_NAMES[sec]}</span>
            </button>
          )
        })}
      </figcaption>
    </figure>
  )
}

function ExamReviewPanel({ sessionId }: { sessionId: number }) {
  const [open, setOpen] = useState(false)
  const review = useQuery({
    queryKey: ['exam-review', sessionId],
    queryFn: () => unwrap(api.GET('/api/exams/{session_id}/review', {
      params: { path: { session_id: sessionId } },
    })),
    enabled: open,
  })
  return (
    <div className="mt-10">
      <button type="button" className="secondary small" onClick={() => setOpen((o) => !o)}>
        {open ? 'Ẩn bài làm' : 'Xem lại bài làm'}
      </button>
      {open && review.isPending && <p className="muted mt-8">Đang tải bài làm…</p>}
      {open && review.error && <p role="alert" className="error">{review.error.message}</p>}
      {open && review.data && (
        review.data.length > 0
          ? <ReviewList items={review.data} />
          : <p className="muted mt-8">Phiên thi này chưa có dữ liệu câu trả lời chi tiết.</p>
      )}
    </div>
  )
}

export default function Progress() {
  const day = localDay()
  const { data, error } = useQuery({
    queryKey: ['stats', 'progress', day],
    queryFn: () => unwrap(api.GET('/api/stats/progress', { params: { query: { day } } })),
  })
  if (error) return <p className="error">{error.message}</p>
  if (!data) return <PageSkeleton lines={6} />
  const hasPractice = data.weeks.some((w) => w.total > 0)
  const sections = data.sections ?? []
  const dictation = data.dictation
  const vocab = data.vocab
  const extMinutes = data.external_listening_minutes_28d ?? 0
  const eloHistory = data.elo_history ?? []
  const readiness = data.readiness

  return (
    <section className="progress wide">
      <h1>Tiến độ</h1>
      <p className="page-intro">Mục tiêu {data.target_level}, từ {data.target_score} điểm mỗi phần</p>
      <div className="progress-layout">
        <div>
          {sections.length > 0 && (
            <>
              <h2>Theo từng kỹ năng (28 ngày)</h2>
              <div className="skill-scale" role="group" aria-label="Vị trí điểm ước tính theo khung CEFR">
                <div className="skill-scale-row skill-scale-head" aria-hidden="true">
                  <span />
                  <span className="skill-track-labels">{CEFR_BANDS.map((b) => <span key={b.label}>{b.label}</span>)}</span>
                  <span>Đúng</span>
                </div>
                {sections.map((s) => (
                  <div key={s.section} className="skill-scale-row">
                    <span className="skill-name"><strong>{SECTION_NAMES[s.section]}</strong> <span className="muted">{s.level}, {Math.round(s.rating)} điểm</span></span>
                    <span className="skill-track" aria-hidden="true">
                      <span className="skill-reach" style={{ width: `${ratingPct(s.rating)}%`, background: SERIES_COLORS[s.section] }} />
                      <span className="skill-target" style={{ left: `${ratingPct(data.target_score)}%` }} />
                    </span>
                    <strong className="num">{s.total_28d > 0
                      ? `${s.correct_28d}/${s.total_28d} · ${Math.round((100 * s.correct_28d) / s.total_28d)}%`
                      : 'Chưa luyện'}</strong>
                  </div>
                ))}
                <p className="hint">Vạch đứng là mục tiêu {data.target_level}, {data.target_score} điểm.</p>
              </div>
            </>
          )}

          {eloHistory.length >= 2 && (
            <>
              <h2>Điểm ước tính trong 8 tuần</h2>
              <EloChart points={eloHistory} targetScore={data.target_score} />
            </>
          )}

          <h2>Độ chính xác trong 4 tuần</h2>
          <p className="hint">Chỉ tính các lượt luyện nghe, ngữ pháp và đọc. Khi làm ít câu, tỉ lệ đúng dễ thay đổi.</p>
          {hasPractice ? data.weeks.map((w) => (
            <Accuracy key={w.start} label={shortDate(w.start) + ' – ' + shortDate(w.end)} {...w} />
          )) : <p className="muted">Chưa có lượt luyện tập trong 28 ngày qua.</p>}

          <h2>Lịch sử thi thử</h2>
          <p className="hint">Điểm ước tính kèm sai số, so với mục tiêu hiện tại.</p>
          {data.exams.length === 0 && <p className="muted">Chưa có kết quả thi thử.</p>}
          {data.exams.map((e, i) => (
            <details key={i} open={i === 0}>
              <summary>{FORM_NAMES[e.form] ?? `Đề ${e.form}`} · {e.day.split('-').reverse().join('/')}</summary>
              {e.sections.map((s) => (
                <div className="progress-row" key={s.section}>
                  <span>{SECTION_NAMES[s.section]} · {s.level}</span>
                  <span>{s.score} ± {s.se}</span>
                  <strong>{s.score >= data.target_score ? 'Đạt mục tiêu' : 'Còn ' + (data.target_score - s.score) + ' điểm'}</strong>
                </div>
              ))}
              {e.session_id != null && <ExamReviewPanel sessionId={e.session_id} />}
            </details>
          ))}
        </div>
        <div className="progress-side">
          {readiness && (
            <div className={`readiness-card ${readiness.status}`}>
              <strong>Dự báo sẵn sàng thi</strong>
              <p>{readiness.summary_vi}</p>
            </div>
          )}

          {(dictation || vocab || extMinutes > 0) && (
            <dl className="stats stats-spaced">
              {dictation && (
                <div>
                  <dt>Chép chính tả (28 ngày)</dt>
                  <dd>
                    <strong>{dictation.sentences_28d} câu</strong>
                    <span className="muted">
                      {dictation.avg_accuracy_28d === null
                        ? 'chưa có bài xong'
                        : `trung bình ${Math.round(dictation.avg_accuracy_28d * 100)}%`}
                    </span>
                  </dd>
                </div>
              )}
              {vocab && (
                <div>
                  <dt>Từ vựng</dt>
                  <dd>
                    <strong>{vocab.known}/{vocab.total} chắc</strong>
                    <span className="muted">{vocab.learned} đã học · {vocab.reviews_28d} lượt ôn</span>
                  </dd>
                </div>
              )}
              <div>
                <dt>Nghe ngoài (28 ngày)</dt>
                <dd>
                  <strong>{extMinutes} phút</strong>
                  <span className="muted">RFI, TV5Monde…</span>
                </dd>
              </div>
            </dl>
          )}

          {hasPractice && <>
            <div className="page-head">
              <h2>Chủ đề cần ôn</h2>
              <Link to="/mistakes">Mở Sổ lỗi sai</Link>
            </div>
            <p className="hint">Xếp theo số lần sai trong 28 ngày. Mỗi dòng hiển thị số câu đúng trên tổng số lượt làm.</p>
            {data.topics.length === 0 && <p>Chưa có câu sai trong kỳ này.</p>}
            {data.topics.map((t) => (
              <Accuracy key={t.section + '/' + t.topic}
                label={SECTION_NAMES[t.section] + ' · ' + themeName(t.topic)} {...t} />
            ))}
          </>}

        </div>
      </div>
    </section>
  )
}
