import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { api, unwrap } from '../api/client'
import { useToday } from '../api/hooks'
import { FORMAT_NAMES, type PlanTask, type Section, SECTION_NAMES, themeName } from '../api/types'
import { IconCheckCircle, IconMaximize2, IconMinimize2, IconRepeat, IconSliders } from '../components/Icons'
import QuestionCard from '../components/QuestionCard'
import type { Reviewed } from '../components/ReviewList'
import PageSkeleton from '../components/Skeleton'
import SkillMark from '../components/SkillMark'
import TeacherMark from '../components/TeacherMark'
import { useFocusMode } from '../lib/focusMode'
import { localDay } from '../lib/today'

const INTRO: Record<Section, string> = {
  listening: 'Nghe đoạn hội thoại hoặc thông báo rồi chọn câu trả lời. Sau khi trả lời, bạn xem được lời thoại.',
  structures: 'Chọn từ hoặc cấu trúc đúng để hoàn thành câu.',
  reading: 'Đọc văn bản rồi trả lời câu hỏi. Bấm vào một từ để xem nghĩa.',
}

type PracticeStatus = 'all' | 'unseen' | 'mistakes' | 'bookmarked'
type Level = 'A1' | 'A2' | 'B1' | 'B2' | 'C1' | 'C2'

interface FilterState {
  format: string | null
  level: Level | null
  topic: string | null
  status: PracticeStatus
  count: number
}

const EMPTY_FILTER: FilterState = {
  format: null,
  level: null,
  topic: null,
  status: 'all',
  count: 10,
}

const STATUS_LABELS: Record<PracticeStatus, string> = {
  all: 'Tất cả',
  unseen: 'Chưa làm',
  mistakes: 'Hay sai',
  bookmarked: 'Đã lưu',
}

function hasCustomFilter(f: FilterState): boolean {
  return Boolean(f.format || f.level || f.topic || f.status !== 'all')
}

function filterSummary(f: FilterState): string {
  const parts: string[] = []
  if (f.level) parts.push(f.level)
  if (f.format) parts.push(FORMAT_NAMES[f.format] ?? f.format)
  if (f.topic) parts.push(themeName(f.topic))
  if (f.status !== 'all') parts.push(STATUS_LABELS[f.status])
  return parts.join(' · ')
}

export default function Practice() {
  const section = (useParams().section ?? 'listening') as Section
  const today = useToday()
  const task = today.data?.tasks.find((t) => t.kind === section)
  if (!Object.hasOwn(INTRO, section)) return <p>Không có phần này.</p>
  if (today.isError) return <p className="error">{today.error.message}</p>
  if (!task || !today.isFetchedAfterMount) return <PageSkeleton lines={5} />
  return <PracticeSession key={section + today.data?.day} section={section} task={task} />
}

function PracticeSession({ section, task }: { section: Section; task: PlanTask }) {
  const qc = useQueryClient()
  const { focused, toggleFocused } = useFocusMode()
  const filtersQuery = useQuery({
    queryKey: ['practice-filters', section],
    queryFn: () => unwrap(api.GET('/api/practice/filters', {
      params: { query: { section } },
    })),
    retry: false,
  })
  const [active, setActive] = useState<FilterState>(EMPTY_FILTER)
  const [draft, setDraft] = useState<FilterState>(EMPTY_FILTER)
  const [panelOpen, setPanelOpen] = useState(false)
  // Keep the current answer visible while today's progress refreshes.
  const [batch, setBatch] = useState(() => ({
    items: task.remaining_ids ?? task.item_ids, total: task.planned,
  }))
  const [index, setIndex] = useState(0)
  const [answers, setAnswers] = useState<{ id: string; correct: boolean }[]>([])
  const [exam, setExam] = useState(false)
  const [firstBatch, setFirstBatch] = useState(true)
  const [loadingMore, setLoadingMore] = useState(false)
  const [loadError, setLoadError] = useState<string | null>(null)

  const customActive = hasCustomFilter(active)

  function startBatch(items: string[], total: number) {
    setBatch({ items, total })
    setIndex(0)
    setAnswers([])
    setFirstBatch(false)
    setPanelOpen(false)
  }

  async function fetchBatch(nextFilter: FilterState) {
    setLoadError(null)
    if (!hasCustomFilter(nextFilter)) {
      setActive(EMPTY_FILTER)
      setDraft(EMPTY_FILTER)
      startBatch(task.remaining_ids ?? task.item_ids, task.planned)
      return
    }
    setLoadingMore(true)
    try {
      const next = await unwrap(api.GET('/api/practice/next', {
        params: {
          query: {
            section,
            count: nextFilter.count,
            day: localDay(),
            ...(nextFilter.format ? { format: nextFilter.format } : {}),
            ...(nextFilter.level ? { level: nextFilter.level } : {}),
            ...(nextFilter.topic ? { topic: nextFilter.topic } : {}),
            ...(nextFilter.status !== 'all' ? { status: nextFilter.status } : {}),
          },
        },
      }))
      setActive(nextFilter)
      setDraft(nextFilter)
      startBatch(next.item_ids, next.item_ids.length)
    } catch (err) {
      setLoadError(err instanceof Error ? err.message : 'Không tải được bộ lọc.')
    } finally {
      setLoadingMore(false)
    }
  }

  async function more() {
    setLoadError(null)
    setLoadingMore(true)
    try {
      const next = await unwrap(api.GET('/api/practice/next', {
        params: {
          query: {
            section,
            count: active.count,
            day: localDay(),
            ...(active.format ? { format: active.format } : {}),
            ...(active.level ? { level: active.level } : {}),
            ...(active.topic ? { topic: active.topic } : {}),
            ...(active.status !== 'all' ? { status: active.status } : {}),
          },
        },
      }))
      startBatch(next.item_ids, next.item_ids.length)
      void qc.invalidateQueries({ queryKey: ['today'] })
      void qc.invalidateQueries({ queryKey: ['practice-filters', section] })
    } catch (err) {
      setLoadError(err instanceof Error ? err.message : 'Không tải được bài mới.')
    } finally {
      setLoadingMore(false)
    }
  }

  function handleAnswered(a: Reviewed) {
    setAnswers((prev) => [...prev, { id: a.question.id, correct: a.result.correct }])
  }

  const { items, total } = batch
  const finished = index >= items.length
  const filters = filtersQuery.data
  const formats = filters?.formats ?? []
  const levels = filters?.levels ?? []
  const topics = filters?.topics ?? []
  const correctCount = answers.filter((a) => a.correct).length
  const wrongIds = [...new Set(answers.filter((a) => !a.correct).map((a) => a.id))]
  const sessionPct = answers.length > 0 ? Math.round((correctCount / answers.length) * 100) : 0

  const position = total - items.length + index + 1
  const showIntro = firstBatch && !finished && position === 1
  const examToggle = section === 'listening' && (
    <label className="field inline">
      <input type="checkbox" checked={exam} onChange={(e) => setExam(e.target.checked)} />
      Chế độ thi thật (chỉ nghe một lần)
    </label>
  )

  return (
    <>
      <header className="page-head practice-head">
        <h1><SkillMark kind={section} />{SECTION_NAMES[section]}</h1>
        <div className="page-head-meta">
          {!finished && items.length > 0 && answers.length > 0 && (
            <span className="score-pill">Đúng {correctCount}/{answers.length}</span>
          )}
          {!finished && items.length > 0 && (
            <span className="counter">Câu {position} / {total}</span>
          )}
          <button
            type="button"
            className="secondary small button-icon"
            aria-expanded={panelOpen}
            onClick={() => setPanelOpen((v) => !v)}
          >
            <IconSliders size={14} />
            <span>Lọc</span>
          </button>
          <button
            type="button"
            className="secondary small button-icon focus-toggle-btn"
            aria-pressed={focused}
            onClick={toggleFocused}
          >
            {focused ? <IconMinimize2 size={14} /> : <IconMaximize2 size={14} />}
            <span>{focused ? 'Hiện menu' : 'Tập trung'}</span>
          </button>
        </div>
      </header>
      {!finished && total > 0 && (
        <span className="session-progress" data-skill={section} aria-hidden="true">
          <span style={{ width: `${Math.min(100, ((position - 1) / total) * 100)}%` }} />
        </span>
      )}
      {showIntro && (
        <div className="practice-intro">
          <p className="page-intro">{INTRO[section]}</p>
          {!panelOpen && examToggle}
        </div>
      )}

      {panelOpen && (
        <section className="filter-panel" aria-label="Bộ lọc luyện tập">
          {filtersQuery.isError && <p className="error">{filtersQuery.error.message}</p>}
          {formats.length > 0 && (
            <div className="format-bar" role="group" aria-label="Lọc theo dạng bài">
              {formats.map((f) => (
                <button
                  key={f.value}
                  type="button"
                  className={active.format === f.value ? 'chip active' : 'chip'}
                  aria-pressed={active.format === f.value}
                  disabled={loadingMore}
                  onClick={() => void fetchBatch({ ...active, format: f.value })}
                >
                  {FORMAT_NAMES[f.value] ?? f.value} ({f.count})
                </button>
              ))}
            </div>
          )}
          {examToggle}
          {filters && <div className="filter-row">
            <label>
              Cấp độ
              <select
                aria-label="Lọc cấp độ"
                value={draft.level ?? ''}
                onChange={(e) => setDraft((d) => ({ ...d, level: (e.target.value || null) as Level | null }))}
              >
                <option value="">Tất cả cấp</option>
                {levels.map((lvl) => (
                  <option key={lvl.value} value={lvl.value}>{lvl.value} ({lvl.count})</option>
                ))}
              </select>
            </label>
            <label>
              Chủ đề
              <select
                aria-label="Lọc chủ đề"
                value={draft.topic ?? ''}
                onChange={(e) => setDraft((d) => ({ ...d, topic: e.target.value || null }))}
              >
                <option value="">Tất cả chủ đề</option>
                {topics.map((t) => (
                  <option key={t.value} value={t.value}>{themeName(t.value)} ({t.count})</option>
                ))}
              </select>
            </label>
            <label>
              Trạng thái
              <select
                aria-label="Lọc trạng thái"
                value={draft.status}
                onChange={(e) => setDraft((d) => ({ ...d, status: e.target.value as PracticeStatus }))}
              >
                <option value="all">Tất cả</option>
                <option value="unseen">Chưa làm ({filters.unseen_count})</option>
                <option value="mistakes">Hay sai ({filters.mistake_count})</option>
                <option value="bookmarked">Đã lưu ({filters.bookmarked_count})</option>
              </select>
            </label>
            <label>
              Số câu
              <select
                aria-label="Số câu mỗi lượt"
                value={draft.count}
                onChange={(e) => setDraft((d) => ({ ...d, count: Number(e.target.value) }))}
              >
                <option value={5}>5 câu</option>
                <option value={10}>10 câu</option>
                <option value={20}>20 câu</option>
              </select>
            </label>
          </div>}
          <div className="actions">
            <button
              type="button"
              disabled={loadingMore || !filters}
              onClick={() => void fetchBatch(draft)}
            >
              Áp dụng lọc
            </button>
          </div>
        </section>
      )}

      {customActive && (
        <p className="hint active-filter">
          <span>Đang lọc: <strong>{filterSummary(active)}</strong> ({active.count} câu/lượt)</span>
          <button type="button" className="link" disabled={loadingMore} onClick={() => void fetchBatch(EMPTY_FILTER)}>
            Về bài hôm nay
          </button>
        </p>
      )}
      {loadError && <p role="alert" className="error">{loadError}</p>}

      {total === 0 && !customActive && (
        <div className="notice">
          Hôm nay chưa có bài cho phần này. Thử bấm Luyện thêm hoặc mở Lọc để chọn bài khác.
        </div>
      )}
      {total === 0 && customActive && (
        <div className="notice">
          Không tìm thấy câu phù hợp cho bộ lọc <strong>{filterSummary(active)}</strong>.
        </div>
      )}

      {!finished && (
        <QuestionCard
          key={items[index]}
          questionId={items[index]}
          mode={exam ? 'exam' : 'practice'}
          onNext={() => setIndex((i) => i + 1)}
          onAnswered={handleAnswered}
        />
      )}

      {finished && (
        <section className="done-box summary-card">
          {total > 0 && (
            <h2 className="feedback-title">
              <IconCheckCircle size={20} className="task-done-icon" />
              <span>
                {customActive
                  ? `Xong lượt luyện: ${filterSummary(active)}`
                  : `Xong phần ${SECTION_NAMES[section].toLowerCase()} hôm nay`}
              </span>
            </h2>
          )}
          {answers.length > 0 && (
            <div className="summary-score">
              <TeacherMark correct={correctCount} total={answers.length} />
              <div className="today-overall-meta">
                <span>Kết quả lượt vừa rồi</span>
                <strong className="num">{correctCount}/{answers.length} câu đúng ({sessionPct}%)</strong>
              </div>
            </div>
          )}
          <div className="actions">
            {wrongIds.length > 0 && (
              <button
                type="button"
                className="secondary button-icon"
                onClick={() => startBatch(wrongIds, wrongIds.length)}
              >
                <IconRepeat size={15} />
                <span>Làm lại {wrongIds.length} câu vừa sai</span>
              </button>
            )}
            <button type="button" onClick={more} disabled={loadingMore} aria-busy={loadingMore}>
              Luyện thêm {active.count} câu
            </button>
            <Link className="button secondary" to="/">Về trang Hôm nay</Link>
          </div>
        </section>
      )}
    </>
  )
}
