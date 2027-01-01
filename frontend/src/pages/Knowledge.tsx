import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { api, unwrap } from '../api/client'
import { type GrammarNoteSummary, type Refresher, themeName, type VerbTable } from '../api/types'
import ClickableText from '../components/ClickableText'
import { IconBookmark, IconCheckCircle, IconPrinter, IconRepeat, IconVolume2 } from '../components/Icons'
import NoteText from '../components/NoteText'
import QuestionCard from '../components/QuestionCard'
import type { Reviewed } from '../components/ReviewList'
import PageSkeleton from '../components/Skeleton'
import { useToast } from '../components/Toast'
import { COMPARISON_SHEETS } from '../lib/comparisons'
import { speak } from '../lib/french'
import { localDay } from '../lib/today'

type Tab = 'toc' | 'handbook' | 'compare' | 'verbs'

const LEVEL_NAMES: Record<string, string> = {
  A1: 'Mới bắt đầu', A2: 'Sơ cấp', B1: 'Trung cấp', B2: 'Trên trung cấp', C1: 'Nâng cao',
}

const TENSE_LABELS: Record<string, string> = {
  present: 'Présent',
  imparfait: 'Imparfait',
  passe_compose: 'Passé composé',
  plus_que_parfait: 'Plus-que-parfait',
  futur: 'Futur simple',
  conditionnel: 'Conditionnel',
  subjonctif: 'Subjonctif',
  imperatif: 'Impératif',
}

const TENSE_ORDER = [
  'present', 'imparfait', 'passe_compose', 'plus_que_parfait',
  'futur', 'conditionnel', 'subjonctif', 'imperatif',
]

const STALE_DAYS = 14

function fold(text: string): string {
  return text.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase()
}

function daysSince(dayStr: string | null | undefined, todayStr: string): number | null {
  if (!dayStr) return null
  const a = new Date(`${dayStr}T00:00:00`).getTime()
  const b = new Date(`${todayStr}T00:00:00`).getTime()
  if (Number.isNaN(a) || Number.isNaN(b)) return null
  return Math.floor((b - a) / 86_400_000)
}

function fullPhrase(pronoun: string, form: string): string {
  if (pronoun.startsWith('(')) return form
  return pronoun.endsWith("'") ? `${pronoun}${form}` : `${pronoun} ${form}`
}

function Meter({ value, total }: { value: number; total: number }) {
  const pct = total > 0 ? Math.round((value / total) * 100) : 0
  return <span className="meter" aria-hidden="true"><span style={{ width: `${pct}%` }} /></span>
}

function MiniPlayButton({ src, label }: { src: string; label: string }) {
  const audio = useRef<{ src: string; el: HTMLAudioElement } | null>(null)
  return (
    <button
      type="button"
      className="play"
      aria-label={`Nghe: ${label}`}
      title="Nghe"
      onClick={() => {
        if (!audio.current || audio.current.src !== src) {
          audio.current = { src, el: new Audio(src) }
        }
        audio.current.el.currentTime = 0
        const p = audio.current.el.play()
        if (p && typeof p.catch === 'function') p.catch(() => {})
      }}
    >
      <svg viewBox="0 0 16 16" width="12" height="12" aria-hidden="true"><path d="M4 2.5v11l9-5.5z" fill="currentColor" /></svg>
    </button>
  )
}

function RefresherSession({
  refresher,
  onClose,
}: {
  refresher: Refresher
  onClose: () => void
}) {
  const qc = useQueryClient()
  const { showToast } = useToast()
  const [index, setIndex] = useState(0)
  const [correct, setCorrect] = useState(0)
  const [answered, setAnswered] = useState(0)
  const [completed, setCompleted] = useState(false)
  const ids = refresher.question_ids
  const finished = index >= ids.length

  const markDone = useMutation({
    mutationFn: () => {
      const covered = [...new Set(ids.map((qid) => refresher.question_note_ids[qid]).filter(Boolean))]
      return unwrap(api.POST('/api/grammar-notes/refresher/complete', {
        body: { note_ids: covered, day: localDay() },
      }))
    },
    onSuccess: () => {
      setCompleted(true)
      showToast('Đã cập nhật mốc ôn tập ngữ pháp', 'ok')
      void qc.invalidateQueries({ queryKey: ['grammar-notes'] })
      void qc.invalidateQueries({ queryKey: ['grammar-refresher'] })
    },
  })

  function handleAnswered(a: Reviewed) {
    setAnswered((n) => n + 1)
    if (a.result.correct) setCorrect((n) => n + 1)
  }

  function advance() {
    const nextIdx = index + 1
    setIndex(nextIdx)
    if (nextIdx >= ids.length && !completed && !markDone.isPending) {
      markDone.mutate()
    }
  }

  const pct = answered > 0 ? Math.round((correct / answered) * 100) : 0
  const currentNoteId = !finished ? refresher.question_note_ids[ids[index]] : null
  const currentNoteTitle = currentNoteId ? refresher.note_titles[currentNoteId] : null

  return (
    <section className="refresher-session">
      <header className="page-head">
        <div>
          <h1>Ôn nhanh kiến thức cũ</h1>
          {currentNoteTitle && (
            <p className="muted mb-0">
              Chủ đề: <Link to={`/knowledge/${currentNoteId}`}>{currentNoteTitle}</Link>
            </p>
          )}
        </div>
        <div className="page-head-meta">
          {!finished && answered > 0 && <span className="score-pill">Đúng {correct}/{answered}</span>}
          {!finished && <span className="counter">Câu {index + 1} / {ids.length}</span>}
        </div>
      </header>
      {!finished && (
        <span className="session-progress" aria-hidden="true">
          <span style={{ width: `${Math.min(100, (index / ids.length) * 100)}%` }} />
        </span>
      )}
      {!finished ? (
        <>
          <QuestionCard
            key={ids[index]}
            questionId={ids[index]}
            mode="practice"
            onNext={advance}
            onAnswered={handleAnswered}
          />
          <div className="actions">
            <button type="button" className="secondary" onClick={onClose}>Quay lại Kiến thức</button>
          </div>
        </>
      ) : (
        <div className="done-box summary-card">
          <h2 className="feedback-title">
            <IconCheckCircle size={20} className="task-done-icon" />
            <span>Đã ôn xong {ids.length} câu kiến thức cũ</span>
          </h2>
          {answered > 0 && (
            <div className="summary-score">
              <div className="today-overall-meta">
                <span>Kết quả lượt ôn</span>
                <strong className="num">{correct}/{answered} câu đúng ({pct}%)</strong>
              </div>
              <span className="meter" aria-hidden="true"><span style={{ width: `${pct}%` }} /></span>
            </div>
          )}
          <div className="actions">
            <button type="button" onClick={onClose}>Về trang Kiến thức</button>
          </div>
        </div>
      )}
    </section>
  )
}

function HandbookTab({
  notes,
  todayStr,
}: {
  notes: GrammarNoteSummary[]
  todayStr: string
}) {
  const qc = useQueryClient()
  const { showToast } = useToast()
  const [search, setSearch] = useState('')
  const [level, setLevel] = useState<string>('all')
  const [pinnedOnly, setPinnedOnly] = useState(false)
  const [pitfallsOnly, setPitfallsOnly] = useState(false)
  const [openMap, setOpenMap] = useState<Record<string, boolean>>({})

  const pinToggle = useMutation({
    mutationFn: (item: GrammarNoteSummary) => unwrap(api.PUT('/api/grammar-notes/{note_id}/bookmark', {
      params: { path: { note_id: item.id } },
      body: { pinned: !item.pinned, note: item.personal_note ?? '', day: todayStr },
    })),
    onSuccess: (_data, item) => {
      showToast(!item.pinned ? 'Đã ghim vào sổ tay' : 'Đã bỏ ghim bài học', !item.pinned ? 'ok' : 'info')
      void qc.invalidateQueries({ queryKey: ['grammar-notes'] })
    },
  })

  const levels = ['all', ...new Set(notes.map((n) => n.level))]
  const needle = fold(search.trim())
  const filtered = notes.filter((n) => {
    if (level !== 'all' && n.level !== level) return false
    if (pinnedOnly && !n.pinned) return false
    if (pitfallsOnly && !n.pitfalls_vi) return false
    if (!needle) return true
    return (
      fold(n.title).includes(needle)
      || fold(n.level).includes(needle)
      || fold(n.body_md ?? '').includes(needle)
      || fold(n.pitfalls_vi ?? '').includes(needle)
      || fold(n.personal_note ?? '').includes(needle)
    )
  })

  function isCardOpen(id: string): boolean {
    if (id in openMap) return openMap[id]
    return pitfallsOnly || pinnedOnly || Boolean(needle)
  }

  function setAllOpen(nextOpen: boolean) {
    const next: Record<string, boolean> = {}
    for (const n of filtered) next[n.id] = nextOpen
    setOpenMap(next)
  }

  return (
    <section className="handbook">
      <div className="handbook-controls print-hide">
        <div className="filters">
          <input
            type="search"
            className="search-input"
            aria-label="Tìm trong sổ tay tóm tắt"
            placeholder="Tìm công thức, bẫy hay gặp, ghi chú riêng…"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
          <button
            type="button"
            className="secondary small button-icon"
            onClick={() => window.print()}
          >
            <IconPrinter size={14} />
            <span>In sổ tay</span>
          </button>
        </div>
        <div className="toolbar">
          <div className="format-bar" role="group" aria-label="Lọc sổ tay">
            {levels.map((lvl) => (
              <button
                key={lvl}
                type="button"
                className={level === lvl ? 'chip active' : 'chip'}
                onClick={() => setLevel(lvl)}
              >
                {lvl === 'all' ? 'Tất cả cấp' : lvl}
              </button>
            ))}
            <button
              type="button"
              className={pinnedOnly ? 'chip active' : 'chip'}
              aria-pressed={pinnedOnly}
              onClick={() => setPinnedOnly((v) => !v)}
            >
              Đã ghim
            </button>
            <button
              type="button"
              className={pitfallsOnly ? 'chip active' : 'chip'}
              aria-pressed={pitfallsOnly}
              onClick={() => setPitfallsOnly((v) => !v)}
            >
              Chỉ xem bẫy hay gặp
            </button>
          </div>
          <div className="words-actions">
            <button type="button" className="link" onClick={() => setAllOpen(true)}>Mở tất cả</button>
            <button type="button" className="link" onClick={() => setAllOpen(false)}>Thu gọn</button>
          </div>
        </div>
      </div>

      {filtered.length === 0 ? (
        <p className="muted">Không có bài học phù hợp với bộ lọc hiện tại.</p>
      ) : (
        <div className="handbook-list">
          {filtered.map((n) => {
            const open = isCardOpen(n.id)
            const age = daysSince(n.last_reviewed_day, todayStr)
            const isStale = age !== null && age >= STALE_DAYS
            return (
              <article key={n.id} className={`handbook-card${n.pinned ? ' pinned' : ''}`}>
                <div className="handbook-card-head">
                  <button
                    type="button"
                    className="handbook-toggle"
                    aria-expanded={open}
                    onClick={() => setOpenMap((prev) => ({ ...prev, [n.id]: !open }))}
                  >
                    <span className="level-tag">{n.level}</span>
                    <span className="handbook-title fr">{n.title}</span>
                    {n.pinned && <span className="pin-badge">Đã ghim</span>}
                    {isStale && <span className="stale-badge">Ôn lại ({age} ngày)</span>}
                  </button>
                  <button
                    type="button"
                    className={n.pinned ? 'bookmark-btn active print-hide' : 'bookmark-btn print-hide'}
                    aria-pressed={n.pinned}
                    aria-label={n.pinned ? `Bỏ ghim ${n.title}` : `Ghim ${n.title}`}
                    disabled={pinToggle.isPending} aria-busy={pinToggle.isPending}
                    onClick={() => pinToggle.mutate(n)}
                  >
                    <IconBookmark size={13} filled={n.pinned} />
                    <span>{n.pinned ? 'Đã ghim' : 'Ghim'}</span>
                  </button>
                </div>

                {open && (
                  <div className="handbook-card-body">
                    {n.personal_note && (
                      <p className="bookmark-note-preview">
                        <strong>Ghi chú riêng:</strong> {n.personal_note}
                      </p>
                    )}
                    {!pitfallsOnly && n.body_md && <NoteText text={n.body_md} />}
                    {!pitfallsOnly && n.examples && n.examples.length > 0 && (
                      <ul className="handbook-examples">
                        {n.examples.slice(0, 2).map((ex) => (
                          <li key={ex.fr}>
                            {ex.audio_url && <MiniPlayButton src={ex.audio_url} label={ex.fr} />}
                            <div>
                              <ClickableText as="span" className="fr" text={ex.fr} />
                              <span className="handbook-ex-vi">{ex.vi}</span>
                            </div>
                          </li>
                        ))}
                      </ul>
                    )}
                    {n.pitfalls_vi && (
                      <div className="pitfalls handbook-pitfalls">
                        <h3>Lỗi hay gặp</h3>
                        <NoteText text={n.pitfalls_vi} />
                      </div>
                    )}
                    <p className="hint mb-0 print-hide">
                      <Link to={`/knowledge/${n.id}`}>Mở bài đầy đủ (kèm kiểm tra nhanh)</Link>
                    </p>
                  </div>
                )}
              </article>
            )
          })}
        </div>
      )}
    </section>
  )
}

function CompareTab() {
  return (
    <section className="compare-section">
      <div className="toolbar print-hide">
        <div className="format-bar" role="navigation" aria-label="Nhảy nhanh tới bảng so sánh">
          {COMPARISON_SHEETS.map((sheet) => (
            <button
              key={sheet.id}
              type="button"
              className="chip"
              onClick={() => document.getElementById(`cmp-${sheet.id}`)?.scrollIntoView({ behavior: 'smooth', block: 'start' })}
            >
              {sheet.level} · {sheet.shortTitle}
            </button>
          ))}
        </div>
        <button
          type="button"
          className="secondary small button-icon"
          onClick={() => window.print()}
        >
          <IconPrinter size={14} />
          <span>In bảng so sánh</span>
        </button>
      </div>

      <div className="compare-list">
        {COMPARISON_SHEETS.map((sheet) => (
          <article key={sheet.id} id={`cmp-${sheet.id}`} className="settings-card compare-card">
            <div className="compare-head">
              <span className="level-tag">{sheet.level}</span>
              <h2 className="mb-0">{sheet.title}</h2>
            </div>
            <p className="page-intro">{sheet.summary}</p>
            <div className="table-scroll">
              <table className="table compare-table">
                <thead>
                  <tr>
                    {sheet.columns.map((col) => <th key={col}>{col}</th>)}
                  </tr>
                </thead>
                <tbody>
                  {sheet.rows.map((row, idx) => (
                    <tr key={idx}>
                      {row.cells.map((cell, cIdx) => (
                        <td key={cIdx} className={cIdx === 0 ? 'compare-key' : undefined}>
                          <div>{cell}</div>
                          {cIdx === row.cells.length - 1 && row.exampleFr && (
                            <div className="compare-example fr">
                              <ClickableText as="span" className="fr" text={row.exampleFr} />
                            </div>
                          )}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {sheet.traps.length > 0 && (
              <div className="pitfalls handbook-pitfalls">
                <h3>Bẫy hay gặp trong TCF</h3>
                <ul>
                  {sheet.traps.map((trap) => <li key={trap}>{trap}</li>)}
                </ul>
              </div>
            )}
          </article>
        ))}
      </div>
    </section>
  )
}

function VerbReferenceTab() {
  const [search, setSearch] = useState('')
  const [level, setLevel] = useState<string>('all')
  const [selected, setSelected] = useState<string | null>(null)

  const refQuery = useQuery({
    queryKey: ['conjugation-reference'],
    queryFn: () => unwrap(api.GET('/api/practice/conjugation/reference')),
    retry: false,
    staleTime: Infinity,
  })

  if (refQuery.isPending) return <PageSkeleton lines={5} />
  if (refQuery.error) return <p className="error">{refQuery.error.message}</p>

  const all: VerbTable[] = refQuery.data ?? []
  const needle = fold(search.trim())
  const filtered = all.filter((v) => {
    if (level !== 'all' && v.level !== level) return false
    if (!needle) return true
    return fold(v.infinitive).includes(needle) || fold(v.meaning_vi).includes(needle)
  })
  const current = filtered.find((v) => v.infinitive === selected) ?? filtered[0] ?? null

  return (
    <section className="verb-ref">
      <div className="filters">
        <input
          type="search"
          className="search-input"
          aria-label="Tìm động từ"
          placeholder="Tìm động từ (tiếng Pháp hoặc nghĩa Việt)…"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
      </div>
      <div className="format-bar" role="group" aria-label="Lọc cấp độ động từ">
        {['all', 'A2', 'B1', 'B2'].map((lvl) => (
          <button
            key={lvl}
            type="button"
            className={level === lvl ? 'chip active' : 'chip'}
            onClick={() => setLevel(lvl)}
          >
            {lvl === 'all' ? `Tất cả (${all.length})` : lvl}
          </button>
        ))}
      </div>

      {filtered.length === 0 ? (
        <p className="muted">Không tìm thấy động từ phù hợp.</p>
      ) : (
        <div className="verb-ref-layout">
          <div className="verb-list" role="listbox" aria-label="Danh sách động từ">
            {filtered.map((v) => {
              const active = current?.infinitive === v.infinitive
              return (
                <button
                  key={v.infinitive}
                  type="button"
                  role="option"
                  aria-selected={active}
                  className={active ? 'verb-list-item active' : 'verb-list-item'}
                  onClick={() => setSelected(v.infinitive)}
                >
                  <span className="fr"><strong>{v.infinitive}</strong></span>
                  <span className="muted">{v.meaning_vi}</span>
                </button>
              )
            })}
          </div>

          {current && (
            <div className="verb-detail">
              <div className="settings-card verb-detail-head">
                <div>
                  <div className="compare-head">
                    <span className="level-tag">{current.level}</span>
                    <h2 className="fr mb-0">{current.infinitive}</h2>
                    <span className="muted">({current.meaning_vi})</span>
                  </div>
                  <p className="hint mb-0 mt-8">
                    Trợ động từ: <strong>{current.aux}</strong> · Quá khứ phân từ: <strong className="fr">{current.pp}</strong>
                    {current.reflexive ? ' · Động từ phản thân' : ''}
                  </p>
                </div>
                <Link
                  className="button small button-icon"
                  to={`/conjugation?verb=${encodeURIComponent(current.infinitive)}`}
                >
                  <IconRepeat size={14} />
                  <span>Luyện riêng « {current.infinitive} »</span>
                </Link>
              </div>

              <div className="verb-tense-grid">
                {TENSE_ORDER.filter((t) => current.tenses[t]?.length).map((tense) => (
                  <article key={tense} className="verb-tense-card">
                    <h3>{TENSE_LABELS[tense] ?? tense}</h3>
                    <ul>
                      {current.tenses[tense].map((row, idx) => (
                        <li key={idx}>
                          <span className="verb-pronoun">{row.pronoun}</span>
                          <span className="fr verb-form">{row.form}</span>
                          <button
                            type="button"
                            className="icon-btn"
                            aria-label={`Nghe ${fullPhrase(row.pronoun, row.form)}`}
                            onClick={() => speak(fullPhrase(row.pronoun, row.form))}
                          >
                            <IconVolume2 size={14} />
                          </button>
                        </li>
                      ))}
                    </ul>
                  </article>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </section>
  )
}

export default function Knowledge() {
  const [params, setParams] = useSearchParams()
  const rawTab = params.get('tab')
  const tab: Tab = rawTab === 'handbook' || rawTab === 'compare' || rawTab === 'verbs' ? rawTab : 'toc'
  const setTab = (next: Tab) => setParams(next === 'toc' ? {} : { tab: next }, { replace: true })

  const todayStr = localDay()
  const [search, setSearch] = useState('')
  const [inRefresher, setInRefresher] = useState(false)

  const notes = useQuery({ queryKey: ['grammar-notes'], queryFn: () => unwrap(api.GET('/api/grammar-notes')) })
  const themes = useQuery({ queryKey: ['vocab-themes'], queryFn: () => unwrap(api.GET('/api/vocab/themes')) })
  const refresher = useQuery({
    queryKey: ['grammar-refresher', todayStr],
    queryFn: () => unwrap(api.GET('/api/grammar-notes/refresher', {
      params: { query: { day: todayStr, count: 5 } },
    })),
    retry: false,
  })

  if (inRefresher && refresher.data && refresher.data.question_ids.length > 0) {
    return (
      <RefresherSession
        refresher={refresher.data}
        onClose={() => setInRefresher(false)}
      />
    )
  }

  const allNotes: GrammarNoteSummary[] = notes.data ?? []
  const allGrammar = allNotes.filter((n) => n.category !== 'strategy')
  const allTips = allNotes.filter((n) => n.category === 'strategy')
  const number = new Map(allGrammar.map((n, i) => [n.id, i + 1]))
  const nextId = allGrammar.find((n) => !n.read)?.id
  const readCount = allGrammar.filter((n) => n.read).length

  const needle = fold(search.trim())
  const grammar = needle
    ? allGrammar.filter((n) => (
      fold(n.title).includes(needle)
      || fold(n.level).includes(needle)
      || fold(n.body_md ?? '').includes(needle)
      || fold(n.pitfalls_vi ?? '').includes(needle)
      || fold(n.personal_note ?? '').includes(needle)
    ))
    : allGrammar
  const tips = needle
    ? allTips.filter((t) => (
      fold(t.title).includes(needle)
      || fold(t.body_md ?? '').includes(needle)
      || fold(t.pitfalls_vi ?? '').includes(needle)
    ))
    : allTips
  const levels = [...new Set(grammar.map((n) => n.level))]
  const filteredThemes = (themes.data ?? []).filter((t) => (
    !needle || fold(themeName(t.theme)).includes(needle) || fold(t.theme).includes(needle) || fold(t.level).includes(needle)
  ))

  const staleCount = refresher.data?.stale_note_ids.length ?? 0
  const refresherCount = refresher.data?.question_ids.length ?? 0

  return (
    <>
      <h1>Kiến thức</h1>
      <p className="page-intro">
        Sổ tay ngữ pháp, bảng so sánh B1–B2, bảng chia 33 động từ và vốn từ theo chủ đề để tra cứu bất cứ lúc nào.
        {allGrammar.length > 0 && ` Bạn đã học ${readCount}/${allGrammar.length} bài.`}
      </p>

      {refresherCount > 0 && (
        <div className={staleCount > 0 ? 'refresher-banner stale print-hide' : 'refresher-banner print-hide'}>
          <p className="mb-0">
            {staleCount > 0
              ? `Có ${staleCount} bài ngữ pháp đã học hơn 14 ngày — ôn nhanh để khỏi quên.`
              : 'Ôn lại ngẫu nhiên các bài ngữ pháp bạn đã học để nhớ lâu hơn.'}
          </p>
          <button
            type="button"
            className={staleCount > 0 ? 'small' : 'secondary small'}
            onClick={() => setInRefresher(true)}
          >
            Ôn nhanh {refresherCount} câu
          </button>
        </div>
      )}

      <div className="tabs print-hide" role="tablist" aria-label="Chế độ xem kiến thức">
        <button type="button" role="tab" aria-selected={tab === 'toc'} className={tab === 'toc' ? 'tab active' : 'tab'} onClick={() => setTab('toc')}>
          Mục lục
        </button>
        <button type="button" role="tab" aria-selected={tab === 'handbook'} className={tab === 'handbook' ? 'tab active' : 'tab'} onClick={() => setTab('handbook')}>
          Sổ tay tóm tắt
        </button>
        <button type="button" role="tab" aria-selected={tab === 'compare'} className={tab === 'compare' ? 'tab active' : 'tab'} onClick={() => setTab('compare')}>
          Bảng so sánh B1–B2
        </button>
        <button type="button" role="tab" aria-selected={tab === 'verbs'} className={tab === 'verbs' ? 'tab active' : 'tab'} onClick={() => setTab('verbs')}>
          Bảng chia động từ
        </button>
      </div>

      {notes.error && <p className="error">{notes.error.message}</p>}

      {tab === 'handbook' && <HandbookTab notes={allGrammar} todayStr={todayStr} />}
      {tab === 'compare' && <CompareTab />}
      {tab === 'verbs' && <VerbReferenceTab />}

      {tab === 'toc' && (
        <>
          <div className="filters">
            <input
              type="search"
              className="search-input"
              aria-label="Tìm bài học hoặc chủ đề"
              placeholder="Tìm bài ngữ pháp, công thức, bẫy, mẹo thi, chủ đề…"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>

          <h2 className="section-title">Ngữ pháp</h2>
          {needle && levels.length === 0 && <p className="muted">Không tìm thấy bài ngữ pháp phù hợp.</p>}
          <div className="toc-levels">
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
                      const age = daysSince(n.last_reviewed_day, todayStr)
                      const isStale = age !== null && age >= STALE_DAYS
                      const state = n.read ? 'read' : n.id === nextId ? 'next' : ''
                      return (
                        <li key={n.id} className={state}>
                          <Link className="toc-row" to={`/knowledge/${n.id}`}>
                            <span className="toc-num">{number.get(n.id)}</span>
                            <span className="toc-title fr">
                              <span>{n.title}</span>
                              {n.pinned && <span className="pin-badge">Đã ghim</span>}
                              {isStale && <span className="stale-badge">Ôn lại</span>}
                            </span>
                            <span className="toc-status">{n.read ? 'Đã học' : state === 'next' ? 'Học tiếp' : ''}</span>
                          </Link>
                        </li>
                      )
                    })}
                  </ol>
                </section>
              )
            })}
          </div>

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
                {needle ? 'Không tìm thấy chủ đề từ vựng phù hợp.' : 'Chưa có từ vựng nào.'}
              </p>
            )
          )}
          <p className="hint">“Đã nhớ chắc” là những từ app dự đoán bạn vẫn nhớ sau ít nhất 3 tuần.</p>
        </>
      )}
    </>
  )
}
