import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { api, unwrap } from '../api/client'
import { SECTION_NAMES } from '../api/types'
import PageSkeleton from '../components/Skeleton'
import { localDay } from '../lib/today'

/** Everything worth seeing again, on one page: due cards, mistakes, old lessons, saved questions. */
export default function Review() {
  const day = localDay()
  const counts = useQuery({
    queryKey: ['review-counts'],
    queryFn: () => unwrap(api.GET('/api/review-counts', { params: { query: { day } } })),
  })
  const mistakes = useQuery({
    queryKey: ['mistakes', 'overview'],
    queryFn: () => unwrap(api.GET('/api/practice/mistakes')),
  })
  const refresher = useQuery({
    queryKey: ['grammar-refresher', day],
    queryFn: () => unwrap(api.GET('/api/grammar-notes/refresher', { params: { query: { day, count: 5 } } })),
    retry: false,
  })

  if (counts.error) return <p className="error">{counts.error.message}</p>
  if (!counts.data) return <PageSkeleton lines={6} />
  const { vocab, mistakes: wrong, bookmarks } = counts.data
  const stale = refresher.data?.stale_note_ids ?? []
  const titles = refresher.data?.note_titles ?? {}
  const worst = (mistakes.data ?? []).filter((m) => !m.due_day || m.due_day <= day).sort((a, b) => b.wrong_count - a.wrong_count).slice(0, 4)
  const nothing = vocab === 0 && wrong === 0 && stale.length === 0

  return (
    <div className="wide">
      <h1>Ôn lại</h1>
      <p className="page-intro">
        {nothing
          ? 'Hôm nay không có gì cần ôn. Từ và câu sai sẽ tự hiện ở đây khi đến lúc xem lại.'
          : 'Ôn đúng lúc sắp quên thì nhớ lâu nhất. Làm từ trên xuống.'}
      </p>

      <ol className="review-list">
        <li data-skill="vocab" className={vocab === 0 ? 'clear' : undefined}>
          <span className="review-count">{vocab}</span>
          <div>
            <h2>Từ đến hạn</h2>
            <p className="muted">{vocab > 0 ? 'Lật thẻ rồi tự chấm xem còn nhớ không.' : 'Không có thẻ nào đến hạn.'}</p>
          </div>
          <div className="review-actions">
            {vocab > 0 && <Link className="button" to="/vocab">Ôn {vocab} thẻ</Link>}
            <Link className="button secondary" to="/vocab?tab=book">Sổ từ</Link>
          </div>
        </li>

        <li className={wrong === 0 ? 'clear' : undefined}>
          <span className="review-count">{wrong}</span>
          <div>
            <h2>Câu sai đến hạn</h2>
            {wrong === 0 ? <p className="muted">Hôm nay không có câu sai nào đến hạn.</p> : (
              <>
                <p className="muted">Những câu bạn sai nhiều nhất:</p>
                <ul className="review-worst">
                  {worst.map((m) => (
                    <li key={m.question_id}>
                      <span className="fr" lang="fr">{m.prompt}</span>
                      <span className="muted">{SECTION_NAMES[m.section]} {m.level}, sai {m.wrong_count} lần</span>
                    </li>
                  ))}
                </ul>
              </>
            )}
          </div>
          <div className="review-actions"><Link className="button" to="/mistakes">Mở Sổ lỗi sai</Link></div>
        </li>

        <li data-skill="lesson" className={stale.length === 0 ? 'clear' : undefined}>
          <span className="review-count">{stale.length}</span>
          <div>
            <h2>Bài ngữ pháp đã lâu chưa xem</h2>
            {stale.length === 0
              ? <p className="muted">Bài đã học quá 14 ngày sẽ hiện ở đây.</p>
              : (
                <ul className="review-worst">
                  {stale.slice(0, 4).map((id) => (
                    <li key={id}><Link className="fr" to={`/knowledge/${id}`}>{titles[id] ?? id}</Link></li>
                  ))}
                </ul>
              )}
          </div>
          <div className="review-actions"><Link className="button secondary" to="/knowledge">Mở Kiến thức</Link></div>
        </li>

        <li className={bookmarks === 0 ? 'clear' : undefined}>
          <span className="review-count">{bookmarks}</span>
          <div>
            <h2>Câu đã lưu</h2>
            <p className="muted">{bookmarks > 0 ? 'Câu bạn đánh dấu để xem lại, kèm ghi chú riêng.' : 'Bấm “Lưu câu” khi luyện để giữ lại câu hay.'}</p>
          </div>
          {bookmarks > 0 && <div className="review-actions"><Link className="button secondary" to="/bookmarks">Xem câu đã lưu</Link></div>}
        </li>
      </ol>
    </div>
  )
}
