import { useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { api, unwrap } from '../api/client'
import { useToday } from '../api/hooks'
import { type PlanTask, type Section, SECTION_NAMES } from '../api/types'
import QuestionCard from '../components/QuestionCard'
import { localDay } from '../lib/today'

const INTRO: Record<Section, string> = {
  listening: 'Nghe đoạn hội thoại hoặc thông báo rồi chọn câu trả lời. Sau khi trả lời, bạn xem được lời thoại.',
  structures: 'Chọn từ hoặc cấu trúc đúng để hoàn thành câu.',
  reading: 'Đọc văn bản rồi trả lời câu hỏi. Bấm vào một từ để xem nghĩa.',
}

export default function Practice() {
  const section = (useParams().section ?? 'listening') as Section
  const today = useToday()
  const task = today.data?.tasks.find((t) => t.kind === section)
  if (!Object.hasOwn(INTRO, section)) return <p>Không có phần này.</p>
  if (today.isError) return <p className="error">{today.error.message}</p>
  if (!task || !today.isFetchedAfterMount) return <p className="muted">Đang tải…</p>
  return <PracticeSession key={section + today.data?.day} section={section} task={task} />
}

function PracticeSession({ section, task }: { section: Section; task: PlanTask }) {
  const qc = useQueryClient()
  // Keep the current answer visible while today's progress refreshes.
  const [batch, setBatch] = useState(() => ({
    items: task.remaining_ids ?? task.item_ids, total: task.planned,
  }))
  const [index, setIndex] = useState(0)
  const [exam, setExam] = useState(false)
  const [loadingMore, setLoadingMore] = useState(false)

  async function more() {
    setLoadingMore(true)
    try {
      const next = await unwrap(api.GET('/api/practice/next', {
        params: { query: { section, count: 10, day: localDay() } },
      }))
      setBatch({ items: next.item_ids, total: next.item_ids.length })
      setIndex(0)
      void qc.invalidateQueries({ queryKey: ['today'] })
    } finally {
      setLoadingMore(false)
    }
  }

  const { items, total } = batch
  const finished = index >= items.length

  return (
    <>
      <header className="page-head">
        <h1>{SECTION_NAMES[section]}</h1>
        {!finished && items.length > 0 && (
          <span className="counter">Câu {total - items.length + index + 1} / {total}</span>
        )}
      </header>
      <p className="page-intro">{INTRO[section]}</p>
      {section === 'listening' && (
        <label className="field inline">
          <input type="checkbox" checked={exam} onChange={(e) => setExam(e.target.checked)} />
          Chế độ thi thật (chỉ nghe một lần)
        </label>
      )}

      {total === 0 && (
        <div className="notice">
          Hôm nay chưa có bài cho phần này, có thể do bộ đề còn ít. Thử luyện thêm, hoặc nhờ
          Claude soạn thêm gói đề.
        </div>
      )}

      {!finished && (
        <QuestionCard
          key={items[index]}
          questionId={items[index]}
          mode={exam ? 'exam' : 'practice'}
          onNext={() => setIndex((i) => i + 1)}
        />
      )}

      {finished && (
        <section className="done-box">
          {total > 0 && <h2>Xong phần {SECTION_NAMES[section].toLowerCase()} hôm nay</h2>}
          <div className="actions">
            <button type="button" onClick={more} disabled={loadingMore}>Luyện thêm 10 câu</button>
            <Link className="button secondary" to="/">Về trang Hôm nay</Link>
          </div>
        </section>
      )}
    </>
  )
}
