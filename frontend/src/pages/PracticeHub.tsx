import { useQueries } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { api, unwrap } from '../api/client'
import { useStats, useToday } from '../api/hooks'
import { FORMAT_NAMES, type Section, SECTION_NAMES, type TaskKind, themeName } from '../api/types'
import PageSkeleton from '../components/Skeleton'
import SkillMark from '../components/SkillMark'

const PARTS: { section: Section; about: string }[] = [
  { section: 'listening', about: '29 câu, 25 phút trong đề thật' },
  { section: 'structures', about: '18 câu, 15 phút trong đề thật' },
  { section: 'reading', about: '29 câu, 45 phút trong đề thật' },
]

const SIDE: { kind: TaskKind; to: string; title: string; about: string }[] = [
  { kind: 'dictation', to: '/dictation', title: 'Chép chính tả', about: 'Nghe từng câu rồi gõ lại, hoặc điền từ còn thiếu.' },
  { kind: 'vocab_new', to: '/vocab?tab=new', title: 'Từ mới', about: 'Học từ theo trình độ bằng thẻ lật.' },
  { kind: 'structures', to: '/conjugation', title: 'Chia động từ', about: 'Gõ nhanh các động từ hay gặp trong đề.' },
]

/** Choose what to practise: by exam part, by kind of text, or by theme. */
export default function PracticeHub() {
  const today = useToday()
  const stats = useStats()
  const filters = useQueries({
    queries: PARTS.map(({ section }) => ({
      queryKey: ['practice-filters', section],
      queryFn: () => unwrap(api.GET('/api/practice/filters', { params: { query: { section } } })),
    })),
  })
  const error = filters.find((f) => f.error)?.error
  if (error) return <p className="error">{error.message}</p>

  function leftToday(kind: TaskKind): number {
    const task = today.data?.tasks.find((t) => t.kind === kind)
    return task ? Math.max(0, task.planned - task.done) : 0
  }

  const count = (i: number, topic: string) => filters[i].data?.topics.find((t) => t.value === topic)?.count ?? 0
  const themes = [...new Set([...(filters[0].data?.topics ?? []), ...(filters[2].data?.topics ?? [])].map((t) => t.value))]
    .sort((a, b) => themeName(a).localeCompare(themeName(b), 'vi'))
  const most = Math.max(1, ...themes.flatMap((t) => [count(0, t), count(2, t)]))

  return (
    <div className="wide">
      <h1>Luyện tập</h1>
      <p className="page-intro">Chọn một phần của đề thi, hoặc luyện riêng dạng bài và chủ đề bạn còn yếu.</p>

      <div className="parts">
        {PARTS.map(({ section, about }, i) => {
          const data = filters[i].data
          const left = leftToday(section)
          const level = stats.data?.[section]?.level
          return (
            <section key={section} className="part" data-skill={section} aria-labelledby={`part-${section}`}>
              <header>
                <SkillMark kind={section} />
                <h2 id={`part-${section}`}>{SECTION_NAMES[section]}</h2>
                {level && <span className="level-tag" title="Trình độ ước tính">{level}</span>}
              </header>
              <p className="muted">{about}</p>
              <Link className="button" to={`/practice/${section}`}>
                {left > 0 ? `Làm ${left} câu hôm nay` : `Luyện ${SECTION_NAMES[section].toLowerCase()}`}
              </Link>
              {data ? (
                <ul className="part-links">
                  {data.formats.map((f) => (
                    <li key={f.value}>
                      <Link to={`/practice/${section}?format=${f.value}`}>
                        <span>{FORMAT_NAMES[f.value] ?? f.value}</span><span className="num">{f.count}</span>
                      </Link>
                    </li>
                  ))}
                  {data.formats.length === 0 && data.levels.map((l) => (
                    <li key={l.value}>
                      <Link to={`/practice/${section}?level=${l.value}`}>
                        <span>Trình độ {l.value}</span><span className="num">{l.count}</span>
                      </Link>
                    </li>
                  ))}
                  <li>
                    <Link to={`/practice/${section}?status=unseen`}>
                      <span>Chưa làm bao giờ</span><span className="num">{data.unseen_count}</span>
                    </Link>
                  </li>
                </ul>
              ) : <PageSkeleton lines={4} />}
            </section>
          )
        })}
      </div>

      <h2 className="section-title">Luyện thêm</h2>
      <ul className="side-skills">
        {SIDE.map((s) => {
          const left = s.to === '/conjugation' ? 0 : leftToday(s.kind)
          return (
            <li key={s.to}>
              <Link to={s.to}>
                <SkillMark kind={s.kind} />
                <span>
                  <strong>{s.title}</strong>
                  <span className="muted">{s.about}</span>
                </span>
                {left > 0 && <span className="muted num">Hôm nay còn {left}</span>}
              </Link>
            </li>
          )
        })}
      </ul>

      {themes.length > 0 && (
        <>
          <h2 className="section-title">Theo chủ đề</h2>
          <p className="muted">Bấm vào số câu để luyện đúng chủ đề đó.</p>
          <table className="theme-table">
            <thead><tr><th scope="col">Chủ đề</th><th scope="col">Nghe</th><th scope="col">Đọc</th></tr></thead>
            <tbody>
              {themes.map((t) => (
                <tr key={t}>
                  <th scope="row">{themeName(t)}</th>
                  {([['listening', 0], ['reading', 2]] as const).map(([section, i]) => {
                    const n = count(i, t)
                    return (
                      <td key={section} data-skill={section}>
                        {n > 0 && (
                          <Link to={`/practice/${section}?topic=${encodeURIComponent(t)}`}
                            aria-label={`${SECTION_NAMES[section]}, ${themeName(t)}: ${n} câu`}>
                            <span className="theme-bar" style={{ width: `${(n / most) * 100}%` }} />
                            <span className="num">{n}</span>
                          </Link>
                        )}
                      </td>
                    )
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </>
      )}
    </div>
  )
}
