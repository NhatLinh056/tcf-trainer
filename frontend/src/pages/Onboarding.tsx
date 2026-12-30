import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { type FormEvent, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api, unwrap } from '../api/client'
import { useChooseLevel, useProfile, useSaveProfile } from '../api/hooks'
import type { CurrentLevel, ProfileIn } from '../api/types'
import PageSkeleton from '../components/Skeleton'
import { frenchDate, localDay } from '../lib/today'

const LEVELS: { value: ProfileIn['target_level']; hint: string }[] = [
  { value: 'A2', hint: 'Giao tiếp cơ bản' },
  { value: 'B1', hint: 'Mức thường được yêu cầu' },
  { value: 'B2', hint: 'Học tập, công việc' },
  { value: 'C1', hint: 'Thành thạo' },
]

const CURRENT: { value: CurrentLevel | ''; name: string; hint: string }[] = [
  { value: '', name: 'Chưa rõ', hint: 'Làm bài kiểm tra 20 câu' },
  { value: 'A1', name: 'A1', hint: 'Mới bắt đầu' },
  { value: 'A2', name: 'A2', hint: 'Hiểu câu ngắn, quen thuộc' },
  { value: 'B1', name: 'B1', hint: 'Xoay xở được khi đi lại, làm việc' },
  { value: 'B2', name: 'B2', hint: 'Theo được tin tức, tranh luận' },
  { value: 'C1', name: 'C1', hint: 'Đọc, nghe gần như thoải mái' },
]

export default function Onboarding() {
  const navigate = useNavigate()
  const qc = useQueryClient()
  const profile = useProfile()
  const save = useSaveProfile()
  const [level, setLevel] = useState<ProfileIn['target_level'] | null>(null)
  const chooseLevel = useChooseLevel()
  const [current, setCurrent] = useState<CurrentLevel | ''>('')
  const [minutes, setMinutes] = useState<string | null>(null)
  const [examDate, setExamDate] = useState<string | null>(null)
  const [spaceCode, setSpaceCode] = useState('')

  const space = useQuery({
    queryKey: ['space-current'],
    queryFn: () => unwrap(api.GET('/api/spaces/current')),
    retry: false,
  })
  const switchSpace = useMutation({
    mutationFn: (spaceId: string) =>
      unwrap(api.POST('/api/spaces/switch', { body: { space_id: spaceId.trim().toLowerCase() } })),
    onSuccess: async () => {
      await qc.invalidateQueries()
      navigate('/')
    },
  })

  if (!profile.data) return <PageSkeleton lines={4} />
  const chosen = level ?? (profile.data.target_level as ProfileIn['target_level'])

  async function submit(event: FormEvent) {
    event.preventDefault()
    if (!profile.data) return
    await save.mutateAsync({
      target_level: chosen,
      exam_date: (examDate ?? profile.data.exam_date) || null,
      daily_minutes: Number(minutes ?? profile.data.daily_minutes),
      ignore_punct: profile.data.ignore_punct,
      ignore_accents: profile.data.ignore_accents,
    })
    if (current) await chooseLevel.mutateAsync(current)
    navigate(current ? '/' : '/placement')
  }
  const pending = save.isPending || chooseLevel.isPending
  const error = save.error ?? chooseLevel.error

  return (
    <div className="today-page first-page">
      <header className="today-head">
        <p className="today-date" lang="fr">{frenchDate(localDay())}</p>
        <h1 className="today-title">Chào bạn, ta bắt đầu nhé</h1>
      </header>
      <form onSubmit={submit}>
        <p className="page-intro">
          Cho app biết bạn đang ở đâu và muốn đến đâu. Nếu chưa chắc trình độ của mình, bạn làm một
          bài kiểm tra ngắn. Mọi lựa chọn đều đổi lại được trong Cài đặt.
        </p>

        <fieldset className="fieldset-plain">
          <legend className="legend-label">Trình độ hiện tại</legend>
          <div className="choice-grid thirds">
            {CURRENT.map((l) => (
              <label key={l.name} className="choice">
                <input
                  type="radio"
                  name="current"
                  value={l.value}
                  checked={current === l.value}
                  onChange={() => setCurrent(l.value)}
                  aria-label={`${l.name} — ${l.hint}`}
                />
                <strong>{l.name}</strong>
                <span className="hint">{l.hint}</span>
              </label>
            ))}
          </div>
        </fieldset>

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
            value={examDate ?? profile.data.exam_date ?? ''}
            onChange={(e) => setExamDate(e.target.value)}
          />
          <span className="hint">Để trống nếu chưa đăng ký.</span>
        </div>

        <div className="field">
          <label htmlFor="minutes">Số phút học mỗi ngày</label>
          <input
            id="minutes"
            type="number"
            required
            min={15}
            max={240}
            value={minutes ?? profile.data.daily_minutes}
            onChange={(e) => setMinutes(e.target.value)}
          />
          <span className="hint">Từ 15 đến 240 phút. Bài học mỗi ngày được chia theo số phút này.</span>
        </div>

        {error && <p className="error">{error.message}</p>}
        <div className="actions">
          <button type="submit" disabled={pending} aria-busy={pending}>
            {current ? 'Bắt đầu học' : 'Làm bài kiểm tra đầu vào'}
          </button>
        </div>
      </form>

      {space.data?.multi_user && (
        <details className="onboarding-restore">
          <summary>Đã có tiến độ trên máy khác? Nhập mã hồ sơ</summary>
          <form
            className="space-switch-form"
            onSubmit={(e) => {
              e.preventDefault()
              if (spaceCode.trim()) switchSpace.mutate(spaceCode)
            }}
          >
            <input
              type="text"
              aria-label="Mã hồ sơ từ thiết bị khác"
              placeholder="Ví dụ: u_a1b2c3d4e5"
              value={spaceCode}
              onChange={(e) => setSpaceCode(e.target.value)}
            />
            <button type="submit" className="secondary" disabled={!spaceCode.trim() || switchSpace.isPending} aria-busy={switchSpace.isPending}>
              Khôi phục hồ sơ
            </button>
          </form>
          {switchSpace.error && <p role="alert" className="error">{switchSpace.error.message}</p>}
        </details>
      )}
    </div>
  )
}
