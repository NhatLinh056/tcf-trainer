import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { api, unwrap } from '../api/client'
import { themeName } from '../api/types'

type Note = { id: string; level: string; title: string; category: string; read: boolean }

function NoteList({ notes }: { notes: Note[] }) {
  return (
    <ul className="list">
      {notes.map((n) => (
        <li key={n.id}>
          <Link className="row" to={`/knowledge/${n.id}`}>
            <span className="fr">{n.title}</span>
            <span className={n.read ? 'read-mark' : 'muted'}>{n.read ? 'Đã học' : n.level}</span>
          </Link>
        </li>
      ))}
    </ul>
  )
}

export default function Knowledge() {
  const notes = useQuery({ queryKey: ['grammar-notes'], queryFn: () => unwrap(api.GET('/api/grammar-notes')) })
  const themes = useQuery({ queryKey: ['vocab-themes'], queryFn: () => unwrap(api.GET('/api/vocab/themes')) })

  const grammar = (notes.data ?? []).filter((n) => n.category !== 'strategy')
  const tips = (notes.data ?? []).filter((n) => n.category === 'strategy')
  const levels = [...new Set(grammar.map((n) => n.level))]

  return (
    <>
      <h1>Kiến thức</h1>
      <p className="page-intro">
        Các bài ngữ pháp theo thứ tự của lộ trình, mẹo làm bài và vốn từ theo chủ đề. Mỗi bài có
        ví dụ để nghe và vài câu kiểm tra nhanh.
      </p>
      {notes.error && <p className="error">{notes.error.message}</p>}

      <h2>Ngữ pháp</h2>
      {levels.map((level) => (
        <section key={level}>
          <h3>{level}</h3>
          <NoteList notes={grammar.filter((n) => n.level === level)} />
        </section>
      ))}

      {tips.length > 0 && (
        <>
          <h2>Mẹo làm bài TCF</h2>
          <NoteList notes={tips} />
        </>
      )}

      <h2>Từ vựng theo chủ đề</h2>
      {themes.data && themes.data.length > 0 ? (
        <table className="table">
          <thead>
            <tr><th>Chủ đề</th><th>Trình độ</th><th>Đã học</th><th>Đã nhớ chắc</th></tr>
          </thead>
          <tbody>
            {themes.data.map((t) => (
              <tr key={`${t.level}-${t.theme}`}>
                <td>{themeName(t.theme)} <span className="muted fr">({t.theme})</span></td>
                <td>{t.level}</td>
                <td>{t.learned}/{t.total}</td>
                <td>{t.known}</td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : (
        themes.isSuccess && <p className="muted">Chưa có từ vựng. Chạy scripts/import.ps1 để nhập bộ từ.</p>
      )}
      <p className="hint">“Đã nhớ chắc” là những từ app dự đoán bạn vẫn nhớ sau ít nhất 3 tuần.</p>
    </>
  )
}
