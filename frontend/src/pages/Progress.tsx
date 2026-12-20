import { useQuery } from '@tanstack/react-query'
import { api, unwrap } from '../api/client'
import { SECTION_NAMES, themeName } from '../api/types'
import { localDay } from '../lib/today'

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

export default function Progress() {
  const day = localDay()
  const { data, error } = useQuery({
    queryKey: ['stats', 'progress', day],
    queryFn: () => unwrap(api.GET('/api/stats/progress', { params: { query: { day } } })),
  })
  if (error) return <p className="error">{error.message}</p>
  if (!data) return <p className="muted">Đang tải…</p>
  const hasPractice = data.weeks.some(w => w.total > 0)
  return (
    <section className="progress">
      <h1>Tiến độ</h1>
      <p className="page-intro">Mục tiêu {data.target_level} · từ {data.target_score} điểm mỗi phần</p>
      <h2>Độ chính xác trong 4 tuần</h2>
      <p className="hint">Chỉ tính các lượt luyện nghe, ngữ pháp và đọc. Khi làm ít câu, tỉ lệ đúng dễ thay đổi.</p>
      {hasPractice ? data.weeks.map(w => (
        <Accuracy key={w.start} label={shortDate(w.start) + ' – ' + shortDate(w.end)} {...w} />
      )) : <p className="muted">Chưa có lượt luyện tập trong 28 ngày qua.</p>}

      {hasPractice && <>
        <h2>Chủ đề cần ôn</h2>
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
        </details>
      ))}
    </section>
  )
}
