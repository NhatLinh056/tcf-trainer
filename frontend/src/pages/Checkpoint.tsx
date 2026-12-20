import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { api, unwrap } from '../api/client'
import QuestionCard from '../components/QuestionCard'
import ReviewList, { type Reviewed } from '../components/ReviewList'
import { localDay } from '../lib/today'

export default function Checkpoint() {
  const { unitId = '' } = useParams()
  const qc = useQueryClient()
  const [day] = useState(localDay)
  const [step, setStep] = useState(0)
  const [answers, setAnswers] = useState<Reviewed[]>([])
  const test = useQuery({
    queryKey: ['checkpoint', unitId, day],
    queryFn: () => unwrap(api.POST('/api/units/{unit_id}/checkpoint/start', {
      params: { path: { unit_id: unitId } }, body: { day },
    })),
    staleTime: Infinity,
    gcTime: 0,
    retry: false,
  })
  const ids = test.data?.question_ids ?? []
  const finish = useMutation({
    mutationFn: (session_id: number) => unwrap(api.POST('/api/units/{unit_id}/checkpoint', {
      params: { path: { unit_id: unitId } }, body: { question_ids: ids, day, session_id },
    })),
    onSuccess: () => {
      for (const key of ['path', 'today']) void qc.invalidateQueries({ queryKey: [key] })
    },
  })
  const answeredAll = ids.length > 0 && step >= ids.length
  const { mutate, isIdle } = finish
  const sessionId = test.data?.session_id
  useEffect(() => {
    if (answeredAll && isIdle && sessionId) mutate(sessionId)
  }, [answeredAll, isIdle, mutate, sessionId])

  if (test.error) return <p className="error">{test.error.message}</p>
  if (!test.data) return <p className="muted">Đang tải…</p>

  if (ids.length === 0) {
    return (
      <>
        <h1>Bài kiểm tra unit</h1>
        <p className="notice">Unit này chưa có đủ câu hỏi để kiểm tra.</p>
        <Link to="/path">Về lộ trình</Link>
      </>
    )
  }

  if (answeredAll) {
    const result = finish.data
    return (
      <>
        <h1>Bài kiểm tra unit</h1>
        {finish.error && <p className="error">{finish.error.message}</p>}
        {!result ? <p className="muted">Đang chấm…</p> : (
          <section className={`feedback ${result.passed ? 'ok' : 'bad'}`} aria-live="polite">
            <h3>
              {result.passed ? 'Đạt ' : 'Chưa đạt 80%: '}
              {Math.round(result.score * ids.length)}/{ids.length} câu đúng
            </h3>
            <p>
              {result.passed
                ? result.status === 'skipped' ? 'Bạn bỏ qua được unit này.' : 'Bạn đã qua unit này.'
                : 'Xem lại bài học và luyện thêm, rồi làm lại bài kiểm tra vào hôm khác.'}
            </p>
            <div className="actions"><Link className="button" to="/path">Về lộ trình</Link></div>
          </section>
        )}
        {result && <ReviewList items={answers} />}
      </>
    )
  }

  return (
    <>
      <header className="page-head">
        <h1>Bài kiểm tra unit</h1>
        <span className="counter">Câu {step + 1} / {ids.length}</span>
      </header>
      <p className="muted">Không hiện đáp án trong lúc làm. Kết quả có ở cuối bài.</p>
      <QuestionCard key={ids[step]} questionId={ids[step]} mode="checkpoint" sessionId={test.data.session_id ?? undefined}
        onNext={() => setStep((s) => s + 1)}
        onAnswered={(a) => setAnswers((list) => [...list, a])} />
    </>
  )
}
