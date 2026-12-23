import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api, unwrap } from '../api/client'
import { type EloPoint, SECTION_NAMES, themeName } from '../api/types'
import ReviewList from '../components/ReviewList'
import PageSkeleton from '../components/Skeleton'
import { localDay } from '../lib/today'

const SERIES_COLORS: Record<string, string> = {
  listening: 'var(--chart-listening)',
  structures: 'var(--ok)',
  reading: 'var(--margin)',
}

function Accuracy({ label, correct, total }: { label: string; correct: number; total: number }) {
  return (
    <div className="progress-row">
      <span>{label}</span>
      {total > 0 ? (
        <>
          <meter min={0} max={total} value={correct} aria-label={label} />
          <strong>{correct}/{total} · {Math.round(100 * correct / total)}%</strong>
        </>
      ) : <span className="muted">Chưa luyện</span>}
    </div>
  )
}

const shortDate = (day: string) => day.slice(5).split('-').reverse().join('/')

function EloChart({ points, targetScore }: { points: EloPoint[]; targetScore: number }) {
  const days = Array.from(new Set(points.map((p) => p.day))).sort()
  if (days.length < 2) return null
  const width = 620
  const height = 190
  const padL = 40
  const padR = 14
  const padT = 14
  const padB = 26
  const innerW = width - padL - padR
  const innerH = height - padT - padB

  const ratings = [...points.map((p) => p.rating), targetScore]
  const minY = Math.max(100, Math.floor((Math.min(...ratings) - 30) / 50) * 50)
  const maxY = Math.min(699, Math.ceil((Math.max(...ratings) + 30) / 50) * 50)
  const xFor = (day: string) => padL + (days.indexOf(day) / (days.length - 1)) * innerW
  const yFor = (val: number) => padT + (1 - (val - minY) / Math.max(1, maxY - minY)) * innerH

  const targetY = yFor(targetScore)
  const sections = (['listening', 'structures', 'reading'] as const).filter((s) =>
    points.some((p) => p.section === s)
  )

  return (
    <figure className="elo-chart" aria-label="Biểu đồ Elo theo thời gian">
      <svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label="Xu hướng điểm Elo 3 kỹ năng">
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
        {sections.map((sec) => {
          const pts = points
            .filter((p) => p.section === sec)
            .sort((a, b) => a.day.localeCompare(b.day))
          const d = pts.map((p) => `${xFor(p.day).toFixed(1)},${yFor(p.rating).toFixed(1)}`).join(' ')
          return (
            <polyline
              key={sec}
              fill="none"
              stroke={SERIES_COLORS[sec]}
              strokeWidth="2.2"
              points={d}
            />
          )
        })}
      </svg>
      <figcaption className="elo-legend">
        {sections.map((sec) => (
          <span key={sec}>
            <i style={{ background: SERIES_COLORS[sec] }} />
            {SECTION_NAMES[sec]}
          </span>
        ))}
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
    <div style={{ marginTop: 10 }}>
      <button type="button" className="secondary small" onClick={() => setOpen((o) => !o)}>
        {open ? 'Ẩn bài làm' : 'Xem lại bài làm'}
      </button>
      {open && review.isPending && <p className="muted" style={{ marginTop: 8 }}>Đang tải bài làm…</p>}
      {open && review.error && <p role="alert" className="error">{review.error.message}</p>}
      {open && review.data && (
        review.data.length > 0
          ? <ReviewList items={review.data} />
          : <p className="muted" style={{ marginTop: 8 }}>Phiên thi này chưa có dữ liệu câu trả lời chi tiết.</p>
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
  const hasPractice = data.weeks.some(w => w.total > 0)
  const sections = data.sections ?? []
  const dictation = data.dictation
  const vocab = data.vocab
  const extMinutes = data.external_listening_minutes_28d ?? 0
  const eloHistory = data.elo_history ?? []
  const readiness = data.readiness

  return (
    <section className="progress">
      <h1>Tiến độ</h1>
      <p className="page-intro">Mục tiêu {data.target_level} · từ {data.target_score} điểm mỗi phần</p>

      {readiness && (
        <div className={`readiness-card ${readiness.status}`}>
          <strong>Dự báo sẵn sàng thi</strong>
          <p>{readiness.summary_vi}</p>
        </div>
      )}

      {(dictation || vocab || extMinutes > 0) && (
        <dl className="stats" style={{ marginTop: 18 }}>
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

      {sections.length > 0 && (
        <>
          <h2>Theo từng kỹ năng (28 ngày)</h2>
          {sections.map(s => (
            <Accuracy
              key={s.section}
              label={`${SECTION_NAMES[s.section]} · ${s.level} (${Math.round(s.rating)})`}
              correct={s.correct_28d}
              total={s.total_28d}
            />
          ))}
        </>
      )}

      {eloHistory.length >= 2 && (
        <>
          <h2>Xu hướng Elo (8 tuần)</h2>
          <EloChart points={eloHistory} targetScore={data.target_score} />
        </>
      )}

      <h2>Độ chính xác trong 4 tuần</h2>
      <p className="hint">Chỉ tính các lượt luyện nghe, ngữ pháp và đọc. Khi làm ít câu, tỉ lệ đúng dễ thay đổi.</p>
      {hasPractice ? data.weeks.map(w => (
        <Accuracy key={w.start} label={shortDate(w.start) + ' – ' + shortDate(w.end)} {...w} />
      )) : <p className="muted">Chưa có lượt luyện tập trong 28 ngày qua.</p>}

      {hasPractice && <>
        <div className="page-head">
          <h2>Chủ đề cần ôn</h2>
          <Link to="/mistakes">Mở Sổ lỗi sai →</Link>
        </div>
        <p className="hint">Xếp theo số lần sai trong 28 ngày. Mỗi dòng hiển thị số câu đúng trên tổng số lượt làm.</p>
        {data.topics.length === 0 && <p>Chưa có câu sai trong kỳ này.</p>}
        {data.topics.map(t => (
          <Accuracy key={t.section + '/' + t.topic}
            label={SECTION_NAMES[t.section] + ' · ' + themeName(t.topic)} {...t} />
        ))}
      </>}

      <h2>Lịch sử thi thử</h2>
      <p className="hint">Điểm ước tính kèm sai số, so với mục tiêu hiện tại.</p>
      {data.exams.length === 0 && <p className="muted">Chưa có kết quả thi thử.</p>}
      {data.exams.map((e, i) => (
        <details key={i} open={i === 0}>
          <summary>Đề {e.form} · {e.day.split('-').reverse().join('/')}</summary>
          {e.sections.map(s => (
            <div className="progress-row" key={s.section}>
              <span>{SECTION_NAMES[s.section]} · {s.level}</span>
              <span>{s.score} ± {s.se}</span>
              <strong>{s.score >= data.target_score ? 'Đạt mục tiêu' : 'Còn ' + (data.target_score - s.score) + ' điểm'}</strong>
            </div>
          ))}
          {e.session_id != null && <ExamReviewPanel sessionId={e.session_id} />}
        </details>
      ))}
    </section>
  )
}
