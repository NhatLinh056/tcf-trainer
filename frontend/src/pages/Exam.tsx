import { useIsMutating, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, unwrap } from '../api/client'
import { useProfile } from '../api/hooks'
import { SECTION_NAMES, formName, themeName } from '../api/types'
import { IconCheck } from '../components/Icons'
import SkillMark from '../components/SkillMark'
import QuestionCard from '../components/QuestionCard'
import ReviewList, { type Reviewed } from '../components/ReviewList'
import { useFocusMode } from '../lib/focusMode'
import { localDay } from '../lib/today'

const CEFR_BANDS = [
  { label: 'A1', min: 100, max: 199 },
  { label: 'A2', min: 200, max: 299 },
  { label: 'B1', min: 300, max: 399 },
  { label: 'B2', min: 400, max: 499 },
  { label: 'C1', min: 500, max: 599 },
  { label: 'C2', min: 600, max: 699 },
]

const TARGET_MIN_SCORE: Record<string, number> = {
  A1: 100, A2: 200, B1: 300, B2: 400, C1: 500, C2: 600,
}

function scorePct(score: number): number {
  return Math.max(0, Math.min(100, ((score - 100) / 599) * 100))
}

function CefrGauges({
  sections,
  targetScore,
}: {
  sections: { section: string; score: number; se: number; level: string }[]
  targetScore?: number
}) {
  return (
    <div className="cefr-gauges" role="group" aria-label="Thước điểm TCF 100–699">
      <div className="cefr-scale-labels" aria-hidden="true">
        {CEFR_BANDS.map((b) => (
          <span key={b.label}>{b.label}</span>
        ))}
      </div>
      {sections.map((s) => {
        const left = scorePct(s.score - s.se)
        const right = scorePct(s.score + s.se)
        const marker = scorePct(s.score)
        const target = targetScore ? scorePct(targetScore) : null
        return (
          <div key={s.section} className="cefr-gauge-row">
            <div className="cefr-gauge-meta">
              <span>{sectionName(s.section)}</span>
              <strong className="num">{s.score} · {s.level}</strong>
            </div>
            <div className="cefr-bar">
              {CEFR_BANDS.map((b) => (
                <span key={b.label} className="cefr-band" />
              ))}
              <span
                className="cefr-se-span"
                style={{ left: `${left}%`, width: `${Math.max(1.5, right - left)}%` }}
                aria-hidden="true"
              />
              {target !== null && (
                <span
                  className="cefr-target-line"
                  style={{ left: `${target}%` }}
                  title={`Mục tiêu ${targetScore}`}
                  aria-hidden="true"
                />
              )}
              <span
                className="cefr-marker"
                style={{ left: `${marker}%` }}
                title={`${sectionName(s.section)}: ${s.score}`}
                aria-hidden="true"
              />
            </div>
          </div>
        )
      })}
    </div>
  )
}

type Started = { session_id: number; form: string; sections: { section: string; minutes: number; question_ids: string[] }[] }

interface SavedSitting {
  session_id: number
  form: string
  sections: Started['sections']
  part: number
  index: number
  deadline: number | null
  answers: Reviewed[]
}

const ACTIVE_KEY = 'tcf_active_exam'

function readSavedSitting(): SavedSitting | null {
  try {
    const raw = localStorage.getItem(ACTIVE_KEY)
    if (!raw) return null
    const parsed = JSON.parse(raw) as SavedSitting
    return typeof parsed.session_id === 'number' && Array.isArray(parsed.sections) ? parsed : null
  } catch {
    return null
  }
}

function writeSavedSitting(snapshot: SavedSitting | null): void {
  try {
    if (snapshot === null) localStorage.removeItem(ACTIVE_KEY)
    else localStorage.setItem(ACTIVE_KEY, JSON.stringify(snapshot))
  } catch {
    // Ignore storage failures.
  }
}

function firstUnanswered(
  sections: Started['sections'], answeredIds: string[]
): { part: number; index: number } {
  const answered = new Set(answeredIds)
  for (let p = 0; p < sections.length; p++) {
    const idx = sections[p].question_ids.findIndex((qid) => !answered.has(qid))
    if (idx !== -1) return { part: p, index: idx }
  }
  return { part: sections.length, index: 0 }
}

const sectionName = (s: string) => SECTION_NAMES[s] ?? s

function clock(ms: number): string {
  const total = Math.ceil(ms / 1000)
  return `${Math.floor(total / 60)}:${String(total % 60).padStart(2, '0')}`
}

/** Where the points were lost: by level, then by topic with a link to practise it. */
function ExamAnalysis({ answers }: { answers: Reviewed[] }) {
  if (answers.length === 0) return null
  const levels = [...new Set(answers.map((a) => a.question.level))].sort()
  const parts = [...new Set(answers.map((a) => a.question.section))]
  const topics = new Map<string, { section: string; topic: string; wrong: number; total: number }>()
  for (const { question: q, result } of answers) {
    const key = `${q.section}:${q.topic}`
    const row = topics.get(key) ?? { section: q.section, topic: q.topic, wrong: 0, total: 0 }
    topics.set(key, { ...row, total: row.total + 1, wrong: row.wrong + (result.correct ? 0 : 1) })
  }
  const weak = [...topics.values()].filter((t) => t.wrong > 0)
    .sort((a, b) => b.wrong - a.wrong || b.wrong / b.total - a.wrong / a.total).slice(0, 5)
  const wrong = answers.filter((a) => !a.result.correct).length
  return (
    <section className="exam-analysis">
      <h3>Mất điểm ở đâu</h3>
      <table className="table">
        <thead><tr><th>Đúng trên số câu đã trả lời</th>{levels.map((l) => <th key={l}>{l}</th>)}</tr></thead>
        <tbody>
          {parts.map((s) => (
            <tr key={s}>
              <td>{sectionName(s)}</td>
              {levels.map((l) => {
                const rows = answers.filter((a) => a.question.section === s && a.question.level === l)
                return <td key={l}>{rows.length ? `${rows.filter((a) => a.result.correct).length}/${rows.length}` : '–'}</td>
              })}
            </tr>
          ))}
        </tbody>
      </table>
      {weak.length > 0 && (
        <>
          <h3>Nên luyện thêm</h3>
          <ul className="links">
            {weak.map((t) => (
              <li key={t.section + t.topic}>
                <Link to={`/practice/${t.section}?topic=${encodeURIComponent(t.topic)}`}>
                  {sectionName(t.section)}: {themeName(t.topic)}
                </Link>{' '}
                <span className="muted">sai {t.wrong}/{t.total} câu</span>
              </li>
            ))}
          </ul>
          <p className="muted">{wrong} câu sai đã vào Sổ lỗi sai và sẽ đến hạn ôn sau 2 ngày.</p>
        </>
      )}
    </section>
  )
}

/** What makes each kind of exam different, shown under its name. */
const FORM_HINTS: Record<string, string> = {
  MIX: 'Đủ 76 câu như thi thật, mỗi lần một đề khác, lấy từ kho luyện.',
  MINI: '26 câu trong 30 phút, để kiểm tra nhanh. Sai số lớn hơn đề đủ.',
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

function Sitting({
  exam,
  initial,
  onReset,
}: {
  exam: Started
  initial?: SavedSitting | null
  onReset: () => void
}) {
  const qc = useQueryClient()
  const profile = useProfile()
  const { setFocused } = useFocusMode()
  const sections = exam.sections.filter((s) => s.question_ids.length > 0)
  const [resumeState] = useState(() => {
    const expired = Boolean(
      initial && initial.deadline !== null && initial.deadline <= Date.now() && initial.part < sections.length
    )
    return {
      part: !initial ? 0 : expired ? initial.part + 1 : initial.part,
      index: initial && !expired ? initial.index : 0,
      deadline: initial && !expired ? initial.deadline : null,
      timedOut: expired,
    }
  })
  const [part, setPart] = useState(resumeState.part)
  const [index, setIndex] = useState(resumeState.index)
  const [deadline, setDeadline] = useState<number | null>(resumeState.deadline)
  const [timedOut, setTimedOut] = useState(resumeState.timedOut)
  const [answers, setAnswers] = useState<Reviewed[]>(() => initial?.answers ?? [])
  const finishTriggered = useRef(false)

  const finish = useMutation({
    mutationFn: () => unwrap(api.POST('/api/exams/{session_id}/finish', {
      params: { path: { session_id: exam.session_id } }, body: { day: localDay() },
    })),
    onSuccess: () => {
      writeSavedSitting(null)
      for (const key of ['exams', 'active-exam', 'today', 'stats', 'mistakes', 'review-counts']) {
        void qc.invalidateQueries({ queryKey: [key] })
      }
    },
  })

  const inProgress = part < sections.length
  useEffect(() => {
    setFocused(inProgress && deadline !== null)
    return () => setFocused(false)
  }, [inProgress, deadline, setFocused])

  useEffect(() => {
    if (inProgress) {
      writeSavedSitting({
        session_id: exam.session_id,
        form: exam.form,
        sections,
        part,
        index,
        deadline,
        answers,
      })
    }
  }, [inProgress, exam.session_id, exam.form, sections, part, index, deadline, answers])

  useEffect(() => {
    if (!inProgress && !finishTriggered.current && !finish.data && !finish.isPending && !finish.error) {
      finishTriggered.current = true
      finish.mutate()
    }
  }, [inProgress, finish])

  useEffect(() => {
    if (!inProgress) return
    const warn = (e: BeforeUnloadEvent) => {
      e.preventDefault()
      e.returnValue = ''
    }
    window.addEventListener('beforeunload', warn)
    return () => window.removeEventListener('beforeunload', warn)
  }, [inProgress])

  function endSection(byTimer: boolean) {
    setDeadline(null)
    setIndex(0)
    setTimedOut(byTimer)
    if (part + 1 >= sections.length) {
      finishTriggered.current = true
      finish.mutate()
    }
    setPart((p) => p + 1)
  }

  if (part >= sections.length) {
    const result = finish.data
    return (
      <section aria-live="polite">
        <h2>Kết quả: {formName(exam.form)}</h2>
        {finish.error && (
          <div className="error">
            <p>{finish.error.message}</p>
            <button type="button" onClick={() => finish.mutate()} disabled={finish.isPending} aria-busy={finish.isPending}>Thử lại</button>
          </div>
        )}
        {!result ? (!finish.error && <p className="muted">Đang chấm…</p>) : (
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
            <CefrGauges
              sections={result.sections}
              targetScore={profile.data?.target_level ? TARGET_MIN_SCORE[profile.data.target_level] : undefined}
            />
            <p className="hint">
              Điểm là ước tính trên thang TCF (100–699) từ đề luyện tập của app, không phải điểm thi
              chính thức. Đề ít câu thì sai số (±) lớn.
            </p>
            <div className="actions">
              <button type="button" className="secondary" onClick={onReset}>Về danh sách đề</button>
            </div>
            <ExamAnalysis answers={answers} />
            <ReviewList items={answers} />
          </>
        )}
      </section>
    )
  }

  const current = sections[part]
  if (deadline === null) {
    return (
      <section className="settings-card exam-intro-card">
        {timedOut && <p className="notice">Hết giờ phần trước.</p>}
        <ol className="exam-stepper" aria-label="Các phần của đề thi">
          {sections.map((sec, idx) => {
            const state = idx < part ? 'done' : idx === part ? 'active' : 'upcoming'
            return (
              <li key={sec.section} className={`exam-step ${state}`}>
                <span className="exam-step-dot" aria-hidden="true">
                  {state === 'done' ? <IconCheck size={12} /> : idx + 1}
                </span>
                <span className="exam-step-meta">
                  <strong>{sectionName(sec.section)}</strong>
                  <span className="hint">{sec.question_ids.length} câu · {sec.minutes} phút</span>
                </span>
              </li>
            )
          })}
        </ol>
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
      <span className="session-progress" aria-hidden="true">
        <span style={{ width: `${Math.min(100, (index / current.question_ids.length) * 100)}%` }} />
      </span>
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
  const qc = useQueryClient()
  const [resumed, setResumed] = useState<SavedSitting | null>(null)
  const [localDraft, setLocalDraft] = useState<SavedSitting | null>(() => readSavedSitting())
  const forms = useQuery({ queryKey: ['exams'], queryFn: () => unwrap(api.GET('/api/exams')) })
  const activeExam = useQuery({
    queryKey: ['active-exam'],
    queryFn: () => unwrap(api.GET('/api/exams/active')),
    retry: false,
  })
  const start = useMutation({
    mutationFn: (form: string) => unwrap(api.POST('/api/exams/{form}/start', {
      params: { path: { form } }, body: { day: localDay() },
    })),
  })
  const abandon = useMutation({
    mutationFn: async (sessionId: number) => {
      await api.DELETE('/api/exams/{session_id}', { params: { path: { session_id: sessionId } } })
    },
    onSettled: () => {
      writeSavedSitting(null)
      setLocalDraft(null)
      setResumed(null)
      void qc.invalidateQueries({ queryKey: ['active-exam'] })
    },
  })

  if (resumed) {
    return (
      <>
        <h1>Thi thử</h1>
        <Sitting
          exam={{ session_id: resumed.session_id, form: resumed.form, sections: resumed.sections }}
          initial={resumed}
          onReset={() => { writeSavedSitting(null); setLocalDraft(null); setResumed(null) }}
        />
      </>
    )
  }

  if (start.data) {
    return (
      <>
        <h1>Thi thử</h1>
        <Sitting
          exam={start.data}
          onReset={() => { writeSavedSitting(null); setLocalDraft(null); start.reset() }}
        />
      </>
    )
  }

  const serverActive = activeExam.data ?? null
  let resumable: SavedSitting | null = null
  if (localDraft && (!activeExam.isSuccess || serverActive === null || serverActive.session_id === localDraft.session_id)) {
    resumable = localDraft
  } else if (serverActive) {
    const filtered = serverActive.sections.filter((s) => s.question_ids.length > 0)
    const pos = firstUnanswered(filtered, serverActive.answered_ids)
    resumable = {
      session_id: serverActive.session_id,
      form: serverActive.form,
      sections: filtered,
      part: pos.part,
      index: pos.index,
      deadline: null,
      answers: [],
    }
  }

  const written = (forms.data ?? []).filter((f) => !FORM_HINTS[f.form])
  const drawn = (forms.data ?? []).filter((f) => FORM_HINTS[f.form])
  const card = (f: NonNullable<typeof forms.data>[number]) => (
    <li key={f.form}>
      <span className="exam-form-name">{formName(f.form)}</span>
      {FORM_HINTS[f.form]
        ? <p className="hint exam-form-hint">{FORM_HINTS[f.form]}</p>
        : <span className="exam-form-state">{f.taken ? 'Đã làm' : 'Chưa làm'}</span>}
      <ul className="exam-form-counts">
        {Object.entries(f.counts).map(([s, n]) => (
          <li key={s}><SkillMark kind={s} size="sm" />{sectionName(s)}<span className="num">{n} câu</span></li>
        ))}
      </ul>
      <button
        type="button"
        onClick={() => { writeSavedSitting(null); setLocalDraft(null); start.mutate(f.form) }}
        disabled={start.isPending} aria-busy={start.isPending}
      >
        {FORM_HINTS[f.form]
          ? `Tạo ${formName(f.form).toLowerCase()} mới`
          : `${f.taken ? 'Làm lại' : 'Làm'} đề ${f.form}`}
      </button>
    </li>
  )

  return (
    <>
      <h1>Thi thử</h1>
      <p className="page-intro">
        Đề thi thử theo dạng TCF: Nghe 25 phút, Ngữ pháp 15 phút, Đọc 45 phút, có đếm giờ và không
        xem đáp án trong lúc làm. Câu hỏi của các đề A, B, C… được giữ riêng đến lần nộp đầu tiên, sau đó mới vào phần luyện tập. Nên làm mỗi tháng một đề, và mỗi tuần một đề trong 4 tuần cuối.
      </p>
      {resumable && (
        <div className="notice">
          <p className="mb-8">
            Bạn đang làm dở <strong>{formName(resumable.form)}</strong> (Phần {Math.min(resumable.part + 1, resumable.sections.length)}/{resumable.sections.length}).
          </p>
          <div className="actions mt-0">
            <button type="button" onClick={() => setResumed(resumable)}>Tiếp tục làm bài</button>
            <button
              type="button"
              className="secondary"
              disabled={abandon.isPending} aria-busy={abandon.isPending}
              onClick={() => abandon.mutate(resumable.session_id)}
            >
              Huỷ phiên dở
            </button>
          </div>
        </div>
      )}
      {forms.error && <p className="error">{forms.error.message}</p>}
      {forms.data && forms.data.length === 0 && (
        <p className="notice">Chưa có đề thi thử. Đề sẽ có trong bộ nội dung tiếp theo.</p>
      )}
      <ul className="exam-forms">{written.map(card)}</ul>
      {drawn.length > 0 && (
        <>
          <h2>Đề tạo tự động</h2>
          <ul className="exam-forms">{drawn.map(card)}</ul>
        </>
      )}
      {start.error && <p className="error">{start.error.message}</p>}
    </>
  )
}
