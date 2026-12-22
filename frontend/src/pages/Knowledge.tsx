import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api, unwrap } from '../api/client'
import { themeName } from '../api/types'

type Note = { id: string; level: string; title: string; category: string; read: boolean }

const LEVEL_NAMES: Record<string, string> = {
  A1: 'Mới bắt đầu', A2: 'Sơ cấp', B1: 'Trung cấp', B2: 'Trên trung cấp', C1: 'Nâng cao',
}

function fold(text: string): string {
  return text.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase()
}

function Meter({ value, total }: { value: number; total: number }) {
  const pct = total > 0 ? Math.round((value / total) * 100) : 0
  return <span className="meter" aria-hidden="true"><span style={{ width: `${pct}%` }} /></span>
}

export default function Knowledge() {
  const [search, setSearch] = useState('')
  const notes = useQuery({ queryKey: ['grammar-notes'], queryFn: () => unwrap(api.GET('/api/grammar-notes')) })
  const themes = useQuery({ queryKey: ['vocab-themes'], queryFn: () => unwrap(api.GET('/api/vocab/themes')) })

  const allGrammar: Note[] = (notes.data ?? []).filter((n) => n.category !== 'strategy')
  const allTips: Note[] = (notes.data ?? []).filter((n) => n.category === 'strategy')
  const number = new Map(allGrammar.map((n, i) => [n.id, i + 1]))
  const nextId = allGrammar.find((n) => !n.read)?.id
  const readCount = allGrammar.filter((n) => n.read).length

  const needle = fold(search.trim())
  const grammar = needle
    ? allGrammar.filter((n) => fold(n.title).includes(needle) || fold(n.level).includes(needle))
    : allGrammar
  const tips = needle ? allTips.filter((t) => fold(t.title).includes(needle)) : allTips
  const levels = [...new Set(grammar.map((n) => n.level))]
  const filteredThemes = (themes.data ?? []).filter((t) => (
    !needle || fold(themeName(t.theme)).includes(needle) || fold(t.theme).includes(needle) || fold(t.level).includes(needle)
  ))

  return (
    <>
      <h1>Kiến thức</h1>
      <p className="page-intro">
        Các bài ngữ pháp theo thứ tự của lộ trình, mẹo làm bài và vốn từ theo chủ đề. Mỗi bài có
        ví dụ để nghe và vài câu kiểm tra nhanh.
        {allGrammar.length > 0 && ` Bạn đã học ${readCount}/${allGrammar.length} bài.`}
      </p>
      <div className="filters">
        <input
          type="search"
          aria-label="Tìm bài học hoặc chủ đề"
          placeholder="Tìm bài ngữ pháp, mẹo thi, chủ đề từ vựng…"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          style={{ maxWidth: 420, width: '100%' }}
        />
      </div>
      {notes.error && <p className="error">{notes.error.message}</p>}

      <h2 className="section-title">Ngữ pháp</h2>
      {needle && levels.length === 0 && <p className="muted">Không tìm thấy bài ngữ pháp phù hợp.</p>}
      {levels.map((level) => {
        const list = grammar.filter((n) => n.level === level)
        const read = list.filter((n) => n.read).length
        return (
          <section key={level} className="toc-level">
            <header className="toc-head">
              <h3><span className="toc-code">{level}</span> <span className="toc-name">{LEVEL_NAMES[level] ?? ''}</span></h3>
              <span className="toc-progress">{read}/{list.length} bài đã học</span>
              <Meter value={read} total={list.length} />
            </header>
            <ol className="toc">
              {list.map((n) => {
                const state = n.read ? 'read' : n.id === nextId ? 'next' : ''
                return (
                  <li key={n.id} className={state}>
                    <Link className="toc-row" to={`/knowledge/${n.id}`}>
                      <span className="toc-num">{number.get(n.id)}</span>
                      <span className="toc-title fr"><span>{n.title}</span></span>
                      <span className="toc-status">{n.read ? 'Đã học' : state === 'next' ? 'Học tiếp' : ''}</span>
                    </Link>
                  </li>
                )
              })}
            </ol>
          </section>
        )
      })}

      {tips.length > 0 && (
        <section className="tips-block">
          <h2 className="section-title">Mẹo làm bài TCF</h2>
          <ul className="tips">
            {tips.map((t) => (
              <li key={t.id} className={t.read ? 'read' : ''}>
                <Link to={`/knowledge/${t.id}`}>
                  <span>{t.title}</span>
                  {t.read && <span className="toc-status">Đã đọc</span>}
                </Link>
              </li>
            ))}
          </ul>
        </section>
      )}

      <h2 className="section-title">Từ vựng theo chủ đề</h2>
      {filteredThemes.length > 0 ? (
        <div className="table-scroll"><table className="table vocab-table">
          <thead>
            <tr><th>Chủ đề</th><th>Trình độ</th><th>Đã học</th><th>Đã nhớ chắc</th></tr>
          </thead>
          <tbody>
            {filteredThemes.map((t) => (
              <tr key={`${t.level}-${t.theme}`}>
                <td>{themeName(t.theme)} <span className="muted fr">{t.theme}</span></td>
                <td>{t.level}</td>
                <td><span className="num">{t.learned}/{t.total}</span><Meter value={t.learned} total={t.total} /></td>
                <td className="num">{t.known}</td>
              </tr>
            ))}
          </tbody>
        </table></div>
      ) : (
        themes.isSuccess && (
          <p className="muted">
            {needle ? 'Không tìm thấy chủ đề từ vựng phù hợp.' : 'Chưa có từ vựng. Chạy scripts/import.ps1 để nhập bộ từ.'}
          </p>
        )
      )}
      <p className="hint">“Đã nhớ chắc” là những từ app dự đoán bạn vẫn nhớ sau ít nhất 3 tuần.</p>
    </>
  )
}
