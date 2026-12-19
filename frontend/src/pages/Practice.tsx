import { useQueryClient } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { api, unwrap } from '../api/client'
import { useToday } from '../api/hooks'
import { type Section, SECTION_NAMES } from '../api/types'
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
  const qc = useQueryClient()
  const [items, setItems] = useState<string[] | null>(null)
  const [index, setIndex] = useState(0)
  const [exam, setExam] = useState(false)
  const [loadingMore, setLoadingMore] = useState(false)

  const task = today.data?.tasks.find((t) => t.kind === section)

  useEffect(() => {
    setItems(null)
    setIndex(0)
  }, [section])

  useEffect(() => {
    if (task && items === null) {
      setItems(task.item_ids)
      setIndex(Math.min(task.done, task.item_ids.length))
    }
  }, [task, items])

  async function more() {
    setLoadingMore(true)
    try {
      const next = await unwrap(api.GET('/api/practice/next', {
        params: { query: { section, count: 10, day: localDay() } },
      }))
      setItems(next.item_ids)
      setIndex(0)
      void qc.invalidateQueries({ queryKey: ['today'] })
    } finally {
      setLoadingMore(false)
    }
  }

  if (!SECTION_NAMES[section] || section === ('dictation' as Section)) return <p>Không có phần này.</p>
  if (today.isError) return <p className="error">{today.error.message}</p>
  if (!items) return <p className="muted">Đang tải…</p>

  const finished = index >= items.length

  return (
    <>
      <header className="page-head">
        <h1>{SECTION_NAMES[section]}</h1>
        {!finished && items.length > 0 && (
          <span className="counter">Câu {index + 1} / {items.length}</span>
        )}
      </header>
      <p className="page-intro">{INTRO[section]}</p>
      {section === 'listening' && (
        <label className="field inline">
          <input type="checkbox" checked={exam} onChange={(e) => setExam(e.target.checked)} />
          Chế độ thi thật (chỉ nghe một lần)
        </label>
      )}

      {items.length === 0 && (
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
          {items.length > 0 && <h2>Xong phần {SECTION_NAMES[section].toLowerCase()} hôm nay</h2>}
          <div className="actions">
            <button type="button" onClick={more} disabled={loadingMore}>Luyện thêm 10 câu</button>
            <Link className="button secondary" to="/">Về trang Hôm nay</Link>
          </div>
        </section>
      )}
    </>
  )
}
