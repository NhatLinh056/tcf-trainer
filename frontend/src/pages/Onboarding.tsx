import { type FormEvent, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useProfile, useSaveProfile } from '../api/hooks'
import type { ProfileIn } from '../api/types'
import PageSkeleton from '../components/Skeleton'

const LEVELS: { value: ProfileIn['target_level']; hint: string }[] = [
  { value: 'A2', hint: 'Giao tiếp cơ bản' },
  { value: 'B1', hint: 'Mức thường được yêu cầu' },
  { value: 'B2', hint: 'Học tập, công việc' },
  { value: 'C1', hint: 'Thành thạo' },
]

export default function Onboarding() {
  const navigate = useNavigate()
  const profile = useProfile()
  const save = useSaveProfile()
  const [level, setLevel] = useState<ProfileIn['target_level'] | null>(null)
  const [examDate, setExamDate] = useState('')

  if (!profile.data) return <PageSkeleton lines={4} />
  const chosen = level ?? (profile.data.target_level as ProfileIn['target_level'])

  async function submit(event: FormEvent) {
    event.preventDefault()
    if (!profile.data) return
    await save.mutateAsync({
      target_level: chosen,
      exam_date: examDate || null,
      daily_minutes: profile.data.daily_minutes,
      ignore_punct: profile.data.ignore_punct,
      ignore_accents: profile.data.ignore_accents,
    })
    navigate('/placement')
  }

  return (
    <form className="settings-card" onSubmit={submit}>
      <h1>Chào bạn, ta bắt đầu nhé</h1>
      <p className="page-intro">
        Chọn trình độ bạn muốn đạt ở kỳ thi TCF và ngày thi (nếu đã biết). Sau đó làm một bài
        kiểm tra ngắn khoảng 20 câu để app biết bạn đang ở đâu. Đổi lại được bất cứ lúc nào
        trong Cài đặt.
      </p>

      <fieldset className="fieldset-plain">
        <legend className="legend-label">Trình độ mục tiêu</legend>
        <div className="choice-grid">
          {LEVELS.map((l) => (
            <label key={l.value} className="choice">
              <input
                type="radio"
                name="level"
                value={l.value}
                checked={chosen === l.value}
                onChange={() => setLevel(l.value)}
                aria-label={`${l.value} — ${l.hint}`}
              />
              <strong>{l.value}</strong>
              <span className="hint">{l.hint}</span>
            </label>
          ))}
        </div>
      </fieldset>

      <div className="field">
        <label htmlFor="exam-date">Ngày thi</label>
        <input
          id="exam-date"
          type="date"
          value={examDate}
          onChange={(e) => setExamDate(e.target.value)}
        />
        <span className="hint">Để trống nếu chưa đăng ký.</span>
      </div>

      {save.error && <p className="error">{save.error.message}</p>}
      <div className="actions">
        <button type="submit" disabled={save.isPending}>
          Làm bài kiểm tra đầu vào
        </button>
      </div>
    </form>
  )
}
