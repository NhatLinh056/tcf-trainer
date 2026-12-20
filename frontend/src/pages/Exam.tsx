import { useIsMutating, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef, useState } from 'react'
import { api, unwrap } from '../api/client'
import { SECTION_NAMES } from '../api/types'
import QuestionCard from '../components/QuestionCard'
import ReviewList, { type Reviewed } from '../components/ReviewList'
import { localDay } from '../lib/today'

type Started = { session_id: number; form: string; sections: { section: string; minutes: number; question_ids: string[] }[] }

const sectionName = (s: string) => SECTION_NAMES[s] ?? s

function clock(ms: number): string {
  const total = Math.ceil(ms / 1000)
  return `${Math.floor(total / 60)}:${String(total % 60).padStart(2, '0')}`
}

/** Counts down to ``deadline`` and calls ``onTimeUp`` once when it is reached. */
function Countdown({ deadline, sessionId, onTimeUp }: {
  deadline: number; sessionId: number; onTimeUp: () => void
}) {
  const submitting = useIsMutating({ mutationKey: ['answer', 'mock', sessionId] })
  const [now, setNow] = useState(() => Date.now())
  const fired = useRef(false)
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 1000)
    return () => clearInterval(timer)
  }, [])
  const left = Math.max(0, deadline - now)
  useEffect(() => {
    if (left === 0 && !submitting && !fired.current) {
      fired.current = true
      onTimeUp()
    }
  }, [left, submitting, onTimeUp])
  return <span className={`countdown${left < 60_000 ? ' low' : ''}`} aria-label="Thời gian còn lại">{clock(left)}</span>
}

function Sitting({ exam }: { exam: Started }) {
  const qc = useQueryClient()
  const sections = exam.sections.filter((s) => s.question_ids.length > 0)
  const [part, setPart] = useState(0)
  const [index, setIndex] = useState(0)
  const [deadline, setDeadline] = useState<number | null>(null)
  const [timedOut, setTimedOut] = useState(false)
  const [answers, setAnswers] = useState<Reviewed[]>([])
  const finish = useMutation({
    mutationFn: () => unwrap(api.POST('/api/exams/{session_id}/finish', {
      params: { path: { session_id: exam.session_id } }, body: { day: localDay() },
    })),
    onSuccess: () => {
      for (const key of ['exams', 'today', 'stats']) void qc.invalidateQueries({ queryKey: [key] })
    },
  })

  function endSection(byTimer: boolean) {
    setDeadline(null)
    setIndex(0)
    setTimedOut(byTimer)
    if (part + 1 >= sections.length) finish.mutate()
    setPart((p) => p + 1)
  }

  if (part >= sections.length) {
    const result = finish.data
    return (
      <section aria-live="polite">
        <h2>Kết quả đề {exam.form}</h2>
        {finish.error && <p className="error">{finish.error.message}</p>}
        {!result ? <p className="muted">Đang chấm…</p> : (
          <>
            <table className="table">
              <thead><tr><th>Phần</th><th>Đúng</th><th>Điểm ước tính</th><th>Trình độ</th></tr></thead>
              <tbody>
                {result.sections.map((s) => (
                  <tr key={s.section}>
                    <td>{sectionName(s.section)}</td>
                    <td>{s.correct}/{s.total}</td>
                    <td>{s.score} ± {s.se}</td>
                    <td>{s.level}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <p className="hint">
              Điểm là ước tính trên thang TCF (100–699) từ đề luyện tập của app, không phải điểm thi
              chính thức. Đề ít câu thì sai số (±) lớn. Các câu của đề này giờ được dùng trong phần luyện tập.
            </p>
            <ReviewList items={answers} />
          </>
        )}
      </section>
    )
  }

  const current = sections[part]
  if (deadline === null) {
    return (
      <section>
        {timedOut && <p className="notice">Hết giờ phần trước.</p>}
        <h2>Phần {part + 1}/{sections.length}: {sectionName(current.section)}</h2>
        <p>{current.question_ids.length} câu, {current.minutes} phút. Không quay lại được câu trước{current.section === 'listening' ? ', mỗi bài chỉ nghe một lần' : ''}.</p>
        <div className="actions">
          <button type="button" onClick={() => setDeadline(Date.now() + current.minutes * 60_000)}>Bắt đầu</button>
        </div>
      </section>
    )
  }

  return (
    <section>
      <header className="page-head">
        <h2>{sectionName(current.section)}</h2>
        <span className="counter">Câu {index + 1} / {current.question_ids.length}</span>
        <Countdown key={part} sessionId={exam.session_id} deadline={deadline} onTimeUp={() => endSection(true)} />
      </header>
      <QuestionCard
        key={current.question_ids[index]}
        questionId={current.question_ids[index]}
        mode="mock"
        sessionId={exam.session_id}
        deadline={deadline}
        onAnswered={(a) => setAnswers((list) => [...list, a])}
        onNext={() => {
          // A pre-deadline answer may arrive after zero. Only Countdown advances then.
          if (Date.now() >= deadline) return
          if (index + 1 < current.question_ids.length) setIndex((i) => i + 1)
          else endSection(false)
        }}
      />
    </section>
  )
}

export default function Exam() {
  const forms = useQuery({ queryKey: ['exams'], queryFn: () => unwrap(api.GET('/api/exams')) })
  const start = useMutation({
    mutationFn: (form: string) => unwrap(api.POST('/api/exams/{form}/start', {
      params: { path: { form } }, body: { day: localDay() },
    })),
  })

  if (start.data) return <><h1>Thi thử</h1><Sitting exam={start.data} /></>

  return (
    <>
      <h1>Thi thử</h1>
      <p className="page-intro">
        Đề thi thử theo dạng TCF: Nghe 25 phút, Ngữ pháp 15 phút, Đọc 45 phút, có đếm giờ và không
        xem đáp án trong lúc làm. Mỗi đề được giữ riêng đến lần nộp đầu tiên, sau đó các câu hỏi sẽ xuất hiện trong phần luyện tập. Nên làm trong 4 tuần cuối trước kỳ thi.
      </p>
      {forms.error && <p className="error">{forms.error.message}</p>}
      {forms.data && forms.data.length === 0 && (
        <p className="notice">Chưa có đề thi thử. Đề sẽ có trong bộ nội dung tiếp theo.</p>
      )}
      <ul className="exam-forms">
        {(forms.data ?? []).map((f) => (
          <li key={f.form}>
            <span className="exam-form-name">Đề {f.form}</span>
            <span className="exam-form-counts">
              {Object.entries(f.counts).map(([s, n]) => `${sectionName(s)} ${n} câu`).join(', ')}
              {f.taken ? ' (đã làm)' : ''}
            </span>
            <button type="button" onClick={() => start.mutate(f.form)} disabled={start.isPending}>
              {f.taken ? `Làm lại đề ${f.form}` : `Làm đề ${f.form}`}
            </button>
          </li>
        ))}
      </ul>
      {start.error && <p className="error">{start.error.message}</p>}
    </>
  )
}
