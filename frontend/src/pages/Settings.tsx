import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { type ChangeEvent, type FormEvent, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api, unwrap } from '../api/client'
import { useChooseLevel, useProfile, useSaveProfile } from '../api/hooks'
import { type CurrentLevel, type ProfileIn, SECTION_NAMES } from '../api/types'
import { IconBook, IconMoon, IconSun } from '../components/Icons'
import PageSkeleton from '../components/Skeleton'
import { useToast } from '../components/Toast'
import { useTheme } from '../lib/theme'
import { localDay } from '../lib/today'

const THEME_CHOICES = [
  { id: 'light', label: 'Sáng', when: 'Ban ngày, phòng đủ sáng', Icon: IconSun },
  { id: 'sepia', label: 'Ấm', when: 'Đọc lâu, dưới đèn vàng', Icon: IconBook },
  { id: 'dark', label: 'Tối', when: 'Học khuya, phòng tối', Icon: IconMoon },
] as const

export default function Settings() {
  const profile = useProfile()
  const save = useSaveProfile()
  const qc = useQueryClient()
  const { showToast } = useToast()
  const [draft, setForm] = useState<ProfileIn | null>(null)
  const [restoreMessage, setRestoreMessage] = useState<{ ok: boolean; text: string } | null>(null)
  const [theme, setTheme] = useTheme()

  if (!profile.data) return <PageSkeleton lines={5} />
  const { placement_done: _p, thin_sections: thin, ...saved } = profile.data
  const form = draft ?? saved

  function update<K extends keyof ProfileIn>(key: K, value: ProfileIn[K]) {
    setForm({ ...form, [key]: value })
  }

  function submit(event: FormEvent) {
    event.preventDefault()
    save.mutate(form, {
      onSuccess: () => showToast('Đã lưu cài đặt', 'ok'),
    })
  }

  async function restore(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0]
    event.target.value = ''
    if (!file) return
    try {
      const body = JSON.parse(await file.text())
      await unwrap(api.POST('/api/backup', { body }))
      await qc.invalidateQueries()
      setForm(null)
      setRestoreMessage({ ok: true, text: 'Đã khôi phục tiến độ từ file.' })
      showToast('Đã khôi phục sao lưu', 'ok')
    } catch (error) {
      const text = error instanceof SyntaxError ? 'File không phải JSON hợp lệ.' : String((error as Error).message)
      setRestoreMessage({ ok: false, text: `Không khôi phục được: ${text}` })
    }
  }

  return (
    <>
      <h1>Cài đặt</h1>
      <div className="settings-stack">
        <SpaceSyncCard />
        <section className="settings-card">
          <h2>Hồ sơ học</h2>
          <form onSubmit={submit}>
            <div className="field">
              <label htmlFor="target">Trình độ mục tiêu</label>
              <select
                id="target"
                value={form.target_level}
                onChange={(e) => update('target_level', e.target.value as ProfileIn['target_level'])}
              >
                {['A2', 'B1', 'B2', 'C1'].map((l) => <option key={l}>{l}</option>)}
              </select>
            </div>
            {form.target_level === saved.target_level && thin.length > 0 && (
              <p className="notice">
                Bộ đề ở mức {saved.target_level} còn ít bài cho phần: {thin.map((s) => SECTION_NAMES[s]).join(', ')}.
                Bạn có thể luyện kết hợp thêm cấp độ lân cận bằng nút Lọc trong trang luyện.
              </p>
            )}
            <div className="field">
              <label htmlFor="exam">Ngày thi</label>
              <input id="exam" type="date" value={form.exam_date ?? ''}
                onChange={(e) => update('exam_date', e.target.value || null)} />
            </div>
            <div className="field">
              <label htmlFor="minutes">Số phút học mỗi ngày</label>
              <input id="minutes" type="number" min={15} max={240} step={5} value={form.daily_minutes}
                onChange={(e) => update('daily_minutes', Number(e.target.value))} />
              <span className="hint">Lịch hôm nay và các ngày sau đổi theo số phút này. Bài đã làm vẫn được giữ.</span>
            </div>
            <h3>Chấm chép chính tả</h3>
            <label className="field inline">
              <input type="checkbox" checked={form.ignore_punct}
                onChange={(e) => update('ignore_punct', e.target.checked)} />
              Bỏ qua dấu câu
            </label>
            <label className="field inline">
              <input type="checkbox" checked={form.ignore_accents}
                onChange={(e) => update('ignore_accents', e.target.checked)} />
              Bỏ qua dấu chữ (é, è, ç…)
            </label>
            {save.error && <p className="error">{save.error.message}</p>}
            <div className="actions">
              <button type="submit" disabled={save.isPending} aria-busy={save.isPending}>Lưu cài đặt</button>
              {save.isSuccess && <span className="muted">Đã lưu.</span>}
            </div>
          </form>
        </section>

        <section className="settings-card">
          <h2>Giao diện</h2>
          <p className="hint">Chọn theo ánh sáng chỗ bạn ngồi học.</p>
          <div className="theme-picker" role="group" aria-label="Chế độ màu">
            {THEME_CHOICES.map(({ id, label, when, Icon }) => (
              <button key={id} type="button" aria-pressed={theme === id} onClick={() => setTheme(id)}>
                <span className="theme-mini" data-theme={id} aria-hidden="true">
                  <span className="theme-mini-page">Bonjour<i /></span>
                </span>
                <span className="theme-name"><Icon size={14} />{label}</span>
                <span className="theme-when">{when}</span>
              </button>
            ))}
          </div>
        </section>

        <section className="settings-card">
          <h2>Sao lưu & khôi phục</h2>
          <p className="page-intro">Tiến độ lưu trên máy này. Thỉnh thoảng hãy tải bản sao lưu về để giữ an toàn.</p>
          <div className="actions">
            <a className="button secondary" href={`/api/backup?day=${localDay()}`} download>Tải bản sao lưu</a>
            <label className="button secondary" htmlFor="restore">Khôi phục từ file</label>
            <input id="restore" type="file" accept="application/json,.json" onChange={restore}
              className="sr-only" aria-label="Khôi phục từ file" />
          </div>
          {restoreMessage && (
            <p className={restoreMessage.ok ? 'notice' : 'error'}>{restoreMessage.text}</p>
          )}
        </section>

        <RetakePlacement />
        <FlaggedQuestions />
      </div>
    </>
  )
}

function SpaceSyncCard() {
  const qc = useQueryClient()
  const navigate = useNavigate()
  const { showToast } = useToast()
  const [code, setCode] = useState('')
  const space = useQuery({
    queryKey: ['space-current'],
    queryFn: () => unwrap(api.GET('/api/spaces/current')),
    retry: false,
  })
  const switchSpace = useMutation({
    mutationFn: (spaceId: string) =>
      unwrap(api.POST('/api/spaces/switch', { body: { space_id: spaceId.trim().toLowerCase() } })),
    onSuccess: async () => {
      setCode('')
      await qc.invalidateQueries()
      showToast('Đã chuyển sang hồ sơ đã chọn', 'ok')
    },
  })
  const createSpace = useMutation({
    mutationFn: () => unwrap(api.POST('/api/spaces/new')),
    onSuccess: async () => {
      await qc.invalidateQueries()
      showToast('Đã tạo hồ sơ học mới', 'ok')
      navigate('/onboarding')
    },
  })

  if (!space.data?.multi_user) return null
  const currentId = space.data.space_id ?? ''

  async function copyCode() {
    if (!currentId) return
    try {
      await navigator.clipboard.writeText(currentId)
      showToast('Đã sao chép mã hồ sơ', 'ok')
    } catch {
      showToast(`Mã hồ sơ: ${currentId}`, 'info')
    }
  }

  return (
    <section className="settings-card">
      <h2>Đồng bộ thiết bị & Mã hồ sơ</h2>
      <p className="page-intro">
        Mỗi người / thiết bị có một hồ sơ học riêng biệt. Lưu mã bên dưới để mở tiếp tiến độ của bạn
        trên điện thoại hoặc máy tính khác.
      </p>
      {currentId && (
        <div className="space-code-box">
          <span className="muted">Mã hồ sơ hiện tại:</span>
          <code className="space-code">{currentId}</code>
          <button type="button" className="secondary small" onClick={() => void copyCode()}>
            Sao chép mã
          </button>
        </div>
      )}
      <form
        className="space-switch-form"
        onSubmit={(e) => {
          e.preventDefault()
          if (code.trim()) switchSpace.mutate(code)
        }}
      >
        <input
          type="text"
          aria-label="Mã hồ sơ từ thiết bị khác"
          placeholder="Nhập mã hồ sơ (vd: u_a1b2c3d4e5)"
          value={code}
          onChange={(e) => setCode(e.target.value)}
        />
        <button type="submit" disabled={!code.trim() || switchSpace.isPending} aria-busy={switchSpace.isPending}>
          Mở hồ sơ
        </button>
      </form>
      {(switchSpace.error ?? createSpace.error) && (
        <p role="alert" className="error">{(switchSpace.error ?? createSpace.error)?.message}</p>
      )}
      <div className="actions actions-tight-top">
        <button
          type="button"
          className="secondary small"
          disabled={createSpace.isPending} aria-busy={createSpace.isPending}
          onClick={() => createSpace.mutate()}
        >
          Tạo hồ sơ mới (cho người khác)
        </button>
      </div>
    </section>
  )
}

function FlaggedQuestions() {
  const qc = useQueryClient()
  const flags = useQuery({
    queryKey: ['flagged-questions'],
    queryFn: () => unwrap(api.GET('/api/questions/flags')),
    retry: false,
  })
  const unflag = useMutation({
    mutationFn: async (id: string) => {
      const { response } = await api.DELETE('/api/questions/{question_id}/flag', {
        params: { path: { question_id: id } },
      })
      if (!response.ok) throw new Error(`Không gỡ được báo lỗi (${response.status})`)
    },
    onSuccess: () => void qc.invalidateQueries({ queryKey: ['flagged-questions'] }),
  })
  const list = Array.isArray(flags.data) ? flags.data : []

  return (
    <section className="settings-card">
      <h2>Câu đã báo lỗi</h2>
      {list.length === 0 ? (
        <p className="muted">Hiện không có câu nào đang bị báo lỗi.</p>
      ) : (
        <ul className="flag-list">
          {list.map((q) => (
            <li key={q.question_id} className="mistake-item">
              <div className="mistake-meta">
                <span className="level-tag">{q.level}</span>{' '}
                <span>{SECTION_NAMES[q.section] ?? q.section}</span>
                {q.day && <span className="muted"> · {q.day.split('-').reverse().join('/')}</span>}
                <span className="muted"> · {q.question_id}</span>
              </div>
              <p className="fr mistake-prompt">{q.prompt}</p>
              {q.reason && <p className="hint">Lý do: {q.reason}</p>}
              <button
                type="button"
                className="secondary small"
                disabled={unflag.isPending} aria-busy={unflag.isPending}
                onClick={() => unflag.mutate(q.question_id)}
              >
                Gỡ báo lỗi
              </button>
            </li>
          ))}
        </ul>
      )}
      {unflag.error && <p role="alert" className="error">{unflag.error.message}</p>}
    </section>
  )
}

/** Change the current level: choose it, or take the placement test again. Both save a backup first. */
function RetakePlacement() {
  const { showToast } = useToast()
  const chooseLevel = useChooseLevel()
  const [level, setLevel] = useState<CurrentLevel | ''>('')
  const navigate = useNavigate()
  const qc = useQueryClient()
  const [asking, setAsking] = useState(false)
  const restart = useMutation({
    mutationFn: () => unwrap(api.POST('/api/placement/restart', { body: { day: localDay() } })),
    onSuccess: async (data) => {
      await qc.invalidateQueries({ queryKey: ['placement'] })
      navigate('/placement', { state: { backupFile: data.backup_file } })
      void qc.invalidateQueries({ queryKey: ['profile'] })
    },
  })
  return (
    <section className="settings-card">
      <h2>Trình độ hiện tại</h2>
      <p className="page-intro">
        Tự chọn trình độ, hoặc làm lại bài kiểm tra đầu vào (20 câu rút ngẫu nhiên, ưu tiên câu bạn
        chưa làm). Lộ trình và bài hôm nay sẽ đổi theo. Trước đó app tự lưu một bản sao lưu vào thư
        mục data/backups. Tiến độ học vẫn được giữ.
      </p>
      <form
        className="inline-form"
        onSubmit={(e) => {
          e.preventDefault()
          if (level) chooseLevel.mutate(level, { onSuccess: () => showToast(`Đã đổi trình độ hiện tại sang ${level}`, 'ok') })
        }}
      >
        <label>
          Trình độ hiện tại
          <select value={level} onChange={(e) => setLevel(e.target.value as CurrentLevel | '')}>
            <option value="">Chọn trình độ</option>
            {['A1', 'A2', 'B1', 'B2', 'C1'].map((l) => <option key={l}>{l}</option>)}
          </select>
        </label>
        <button type="submit" disabled={!level || chooseLevel.isPending} aria-busy={chooseLevel.isPending}>Đổi trình độ</button>
      </form>
      {chooseLevel.error && <p className="error">{chooseLevel.error.message}</p>}
      {!asking ? (
        <div className="actions">
          <button type="button" className="secondary" onClick={() => setAsking(true)}>Làm lại bài kiểm tra trình độ</button>
        </div>
      ) : (
        <div className="actions">
          <button type="button" onClick={() => restart.mutate()} disabled={restart.isPending} aria-busy={restart.isPending}>Sao lưu và bắt đầu</button>
          <button type="button" className="secondary" onClick={() => setAsking(false)}>Thôi</button>
        </div>
      )}
      {restart.error && <p className="error">{restart.error.message}</p>}
    </section>
  )
}
