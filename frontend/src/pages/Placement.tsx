import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { api, unwrap } from '../api/client'
import { SECTION_NAMES } from '../api/types'
import QuestionCard from '../components/QuestionCard'
import ReviewList, { type Reviewed } from '../components/ReviewList'
import PageSkeleton from '../components/Skeleton'
import { localDay } from '../lib/today'

export default function Placement() {
  const navigate = useNavigate()
  const backupFile = (useLocation().state as { backupFile?: string } | null)?.backupFile
  const qc = useQueryClient()
  const [started, setStarted] = useState(false)
  const [index, setIndex] = useState(0)
  const [answers, setAnswers] = useState<Reviewed[]>([])
  const ids = useQuery({ queryKey: ['placement'], queryFn: () => unwrap(api.GET('/api/placement')),
    staleTime: Infinity, gcTime: 0 }) // a new draw for each visit, never in the middle of a test
  const complete = useMutation({
    mutationFn: async () =>
      (await unwrap(api.POST('/api/placement/complete', { body: { day: localDay() } }))) as Record<
        string, { rating: number; level: string }
      >,
  })

  if (ids.isError) return <p className="error">{ids.error.message}</p>
  if (!ids.data) return <PageSkeleton lines={4} />
  const list = ids.data.question_ids

  function next() {
    const n = index + 1
    setIndex(n)
    if (n >= list.length) complete.mutate()
  }

  async function finish() {
    for (const key of ['profile', 'today', 'path', 'stats']) {
      await qc.invalidateQueries({ queryKey: [key] })
    }
    navigate('/')
  }

  if (complete.data) {
    return (
      <>
        <h1>Kết quả kiểm tra đầu vào</h1>
        <ul className="results">
          {Object.entries(complete.data).map(([section, r]) => (
            <li key={section}>{SECTION_NAMES[section]}: {r.level}</li>
          ))}
        </ul>
        <p className="page-intro">Lịch học mỗi ngày sẽ bắt đầu từ mức này và tăng dần đến mục tiêu của bạn.</p>
        <div className="actions"><button type="button" onClick={finish}>Đến trang Hôm nay</button></div>
        <ReviewList items={answers} />
      </>
    )
  }

  if (!started) {
    return (
      <>
        <h1>Kiểm tra đầu vào</h1>
        {backupFile && <p className="notice">Đã lưu bản sao lưu: data/backups/{backupFile}</p>}
        <p className="page-intro">
          {list.length > 0
            ? `${list.length} câu trộn cả nghe, ngữ pháp và đọc, từ dễ đến khó. Không có đáp án giữa chừng, và mỗi đoạn nghe chỉ phát một lần như thi thật. Không biết thì cứ chọn câu bạn thấy hợp lý nhất. Câu hỏi được rút ngẫu nhiên, mỗi lần làm là một đề khác.`
            : 'Chưa có câu hỏi nào trong bộ đề, nên app sẽ bắt đầu ở mức A2. Bạn làm lại được sau khi nhập bộ đề.'}
        </p>
        <div className="actions">
          {list.length > 0
            ? <button type="button" onClick={() => setStarted(true)}>Bắt đầu</button>
            : <button type="button" onClick={() => complete.mutate()}>Tiếp tục</button>}
          <Link className="button secondary" to="/onboarding">Tự chọn trình độ</Link>
        </div>
      </>
    )
  }

  return (
    <>
      <header className="page-head">
        <h1>Kiểm tra đầu vào</h1>
        <span className="counter">Câu {Math.min(index + 1, list.length)} / {list.length}</span>
      </header>
      <span className="session-progress" aria-hidden="true">
        <span style={{ width: `${Math.min(100, (index / Math.max(1, list.length)) * 100)}%` }} />
      </span>
      {index < list.length ? (
        <QuestionCard key={list[index]} questionId={list[index]} mode="placement" onNext={next}
          onAnswered={(a) => setAnswers((list) => [...list, a])} />
      ) : (
        <p className="muted">Đang tính kết quả…</p>
      )}
      {complete.error && (
        <div className="error">
          <p>{complete.error.message}</p>
          <button type="button" onClick={() => complete.mutate()} disabled={complete.isPending} aria-busy={complete.isPending}>Thử lại</button>
        </div>
      )}
    </>
  )
}
