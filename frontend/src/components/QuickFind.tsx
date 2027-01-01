import { useQuery } from '@tanstack/react-query'
import { useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api, unwrap } from '../api/client'
import { fold } from '../lib/fold'
import { NAV } from '../lib/nav'
import { IconSearch } from './Icons'

interface Hit {
  group: 'Trang' | 'Bài ngữ pháp' | 'Từ vựng'
  key: string
  title: string
  detail: string
  to: string
  french?: boolean
}

const PAGES: Hit[] = [
  ...NAV.flatMap((s) => [
    { item: s, parent: '' },
    ...(s.children ?? []).map((c) => ({ item: c, parent: s.label })),
  ]).map(({ item, parent }) => ({
    group: 'Trang' as const, key: item.to, title: item.label, detail: parent, to: item.to,
  })),
  { group: 'Trang', key: 'new', title: 'Học từ mới', detail: 'Từ vựng', to: '/vocab?tab=new' },
  { group: 'Trang', key: 'book', title: 'Sổ từ', detail: 'Từ vựng', to: '/vocab?tab=book' },
  { group: 'Trang', key: 'settings', title: 'Cài đặt', detail: '', to: '/settings' },
]

/** Jump to a page or a lesson, or read what a word means, from anywhere. */
export default function QuickFind({ onClose }: { onClose: () => void }) {
  const navigate = useNavigate()
  const [text, setText] = useState('')
  const [word, setWord] = useState('')
  const [active, setActive] = useState(0)
  const list = useRef<HTMLDivElement>(null)
  const q = text.trim()

  useEffect(() => {
    const timer = setTimeout(() => setWord(q.length >= 2 ? q : ''), 180)
    return () => clearTimeout(timer)
  }, [q])

  useEffect(() => {
    const before = document.activeElement
    return () => { if (before instanceof HTMLElement) before.focus() }
  }, [])

  const notes = useQuery({
    queryKey: ['grammar-notes'],
    queryFn: () => unwrap(api.GET('/api/grammar-notes')),
  })
  const words = useQuery({
    queryKey: ['vocab-entries', 'quick', word],
    queryFn: () => unwrap(api.GET('/api/vocab/entries', { params: { query: { q: word, limit: 6 } } })),
    enabled: word !== '',
  })

  const needle = fold(q)
  const match = (s: string) => fold(s).includes(needle)
  const hits: Hit[] = [
    ...PAGES.filter((p) => match(p.title) || (needle !== '' && match(p.detail))).slice(0, q ? 5 : 20),
    ...(q ? (notes.data ?? []).filter((n) => match(n.title) || match(n.body_md)) : [])
      .sort((a, b) => Number(match(b.title)) - Number(match(a.title)))
      .slice(0, 6)
      .map((n) => ({
        group: 'Bài ngữ pháp' as const, key: n.id, title: n.title, detail: n.level, to: `/knowledge/${n.id}`, french: true,
      })),
    ...(q.length >= 2 && word ? (words.data?.items ?? []) : []).slice(0, 6).map((w) => ({
      group: 'Từ vựng' as const, key: w.id, title: w.fr, detail: w.vi, french: true,
      to: `/vocab?tab=book&q=${encodeURIComponent(w.fr)}`,
    })),
  ]
  const at = Math.min(active, Math.max(0, hits.length - 1))

  function go(hit: Hit | undefined) {
    if (!hit) return
    onClose()
    navigate(hit.to)
  }

  function onKeyDown(e: React.KeyboardEvent) {
    if (e.key === 'Escape') onClose()
    else if (e.key === 'Enter') { e.preventDefault(); go(hits[at]) }
    else if (e.key === 'Tab') e.preventDefault() // the input is the only stop in this dialog
    else if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      e.preventDefault()
      if (hits.length === 0) return
      const next = (at + (e.key === 'ArrowDown' ? 1 : hits.length - 1)) % hits.length
      setActive(next)
      list.current?.querySelector(`#find-${next}`)?.scrollIntoView?.({ block: 'nearest' })
    } else return
    e.stopPropagation()
  }

  return (
    <div className="modal-backdrop find-backdrop" onClick={onClose}>
      <div className="find" role="dialog" aria-modal="true" aria-label="Tìm nhanh"
        onClick={(e) => e.stopPropagation()} onKeyDown={onKeyDown}>
        <label className="find-box">
          <IconSearch size={18} />
          <input
            autoFocus
            role="combobox"
            aria-label="Tìm trang, bài ngữ pháp hoặc từ"
            aria-expanded={hits.length > 0}
            aria-controls="find-hits"
            aria-activedescendant={hits.length > 0 ? `find-${at}` : undefined}
            placeholder="Tìm trang, bài ngữ pháp, từ tiếng Pháp hoặc nghĩa"
            value={text}
            onChange={(e) => { setText(e.target.value); setActive(0) }}
          />
        </label>
        <div id="find-hits" className="find-hits" role="listbox" aria-label="Kết quả" ref={list}>
          {hits.map((hit, i) => (
            <div key={hit.group + hit.key}>
              {hit.group !== hits[i - 1]?.group && <p className="find-group">{hit.group}</p>}
              <div id={`find-${i}`} role="option" aria-selected={i === at} className="find-hit"
                onMouseMove={() => setActive(i)} onClick={() => go(hit)}>
                <span className={hit.french ? 'fr' : undefined} lang={hit.french ? 'fr' : undefined}>{hit.title}</span>
                <span className="muted">{hit.detail}</span>
              </div>
            </div>
          ))}
          {hits.length === 0 && !words.isFetching && (
            <p className="find-empty">Không thấy “{q}”. Thử gõ ngắn hơn, không cần gõ dấu.</p>
          )}
        </div>
      </div>
    </div>
  )
}
