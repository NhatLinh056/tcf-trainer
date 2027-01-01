import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { type FormEvent, useRef, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { api, unwrap } from '../api/client'
import { useToday } from '../api/hooks'
import type { VocabCard, VocabEntry } from '../api/types'
import Flashcard from '../components/Flashcard'
import SkillMark from '../components/SkillMark'
import ListenType from '../components/ListenType'
import PageSkeleton from '../components/Skeleton'
import { speak } from '../lib/french'
import { localDay } from '../lib/today'
import { IconVolume2 } from '../components/Icons'

type Tab = 'review' | 'new' | 'book'

function Review() {
  const qc = useQueryClient()
  const [listen, setListen] = useState(false)
  const queue = useQuery({
    queryKey: ['vocab-review'],
    queryFn: () => unwrap(api.GET('/api/vocab/review', { params: { query: { limit: 1000 } } })),
  })
  // A card keeps its due date until it is graded, so this names one showing of one card.
  const graded = useRef<string | null>(null)
  const rate = useMutation({
    mutationFn: (v: { entry_id: string; rating: number }) =>
      unwrap(api.POST('/api/vocab/review', { body: { ...v, day: localDay() } })),
    onSuccess: (_d, v) => {
      qc.setQueryData<VocabCard[]>(['vocab-review'], (cards) => cards?.filter((c) => c.entry.id !== v.entry_id))
      void qc.invalidateQueries({ queryKey: ['today'] })
    },
    onError: () => { graded.current = null },
  })

  if (queue.error) return <p role="alert" className="error">{queue.error.message}</p>
  if (!queue.data) return <PageSkeleton lines={4} />
  const current = queue.data[0]

  /** Ignore a second key press or click that lands before the next card is on screen. */
  function grade(card: VocabCard, rating: number) {
    const showing = `${card.entry.id} ${card.due}`
    if (graded.current === showing) return
    graded.current = showing
    rate.mutate({ entry_id: card.entry.id, rating })
  }

  return (
    <>
      <div className="toolbar">
        <span className="counter">{queue.data.length} thẻ đến hạn</span>
        <label className="field inline m-0">
          <input type="checkbox" checked={listen} onChange={(e) => setListen(e.target.checked)} />
          Nghe rồi gõ
        </label>
      </div>
      {current ? (
        listen ? (
          <ListenType key={current.entry.id} entry={current.entry}
            onResult={(ok) => grade(current, ok ? 3 : 1)} />
        ) : (
          <div className="card-pile" data-under={Math.min(2, queue.data.length - 1)}>
            <Flashcard key={current.entry.id} entry={current.entry}
              onRate={(rating) => grade(current, rating)} />
          </div>
        )
      ) : (
        <div className="done-box">
          <p>Hết thẻ đến hạn. Thẻ bạn chọn "Quên" sẽ quay lại sau vài phút.</p>
          <button type="button" className="secondary" onClick={() => {
            void queue.refetch()
            void qc.invalidateQueries({ queryKey: ['review-counts'] })
          }}>
            Kiểm tra lại
          </button>
        </div>
      )}
      {rate.error && <p className="error">{rate.error.message}</p>}
    </>
  )
}

function NewWords({ onLearned }: { onLearned: () => void }) {
  const qc = useQueryClient()
  const today = useToday()
  const task = today.data?.tasks.find((t) => t.kind === 'vocab_new')
  const learn = useMutation({
    mutationFn: (ids: string[]) =>
      unwrap(api.POST('/api/vocab/learn', { body: { count: Math.max(1, ids.length), day: localDay(), entry_ids: ids } })),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ['vocab-review'] })
      onLearned()
    },
  })
  const more = useMutation({
    mutationFn: () => unwrap(api.POST('/api/vocab/learn', { body: { count: 10, day: localDay() } })),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ['vocab-review'] })
      onLearned()
    },
  })

  if (today.error) return <p role="alert" className="error">{today.error.message}</p>
  if (!task) return <PageSkeleton lines={3} />
  const pending = task.remaining_ids ?? task.item_ids
  return (
    <div>
      {pending.length > 0 && (
        <div className="new-pile" aria-hidden="true">
          <span lang="fr">{pending.length} {pending.length > 1 ? 'mots' : 'mot'}</span>
        </div>
      )}
      <p className="page-intro">
        Từ mới được chọn theo trình độ của bạn. Bấm học để đưa chúng vào phần ôn tập, rồi lật thẻ
        từng từ.
      </p>
      <div className="actions">
        {pending.length > 0 && (
          <button type="button" onClick={() => learn.mutate(pending)} disabled={learn.isPending} aria-busy={learn.isPending}>
            Học {pending.length} từ mới hôm nay
          </button>
        )}
        <button type="button" className="secondary" onClick={() => more.mutate()} disabled={more.isPending} aria-busy={more.isPending}>
          Học thêm 10 từ
        </button>
      </div>
      {(learn.error ?? more.error) && <p className="error">{(learn.error ?? more.error)?.message}</p>}
    </div>
  )
}

function WordBook({ initialQuery }: { initialQuery: string }) {
  const qc = useQueryClient()
  const [q, setQ] = useState(initialQuery)
  const [level, setLevel] = useState('')
  const [source, setSource] = useState<'' | 'content' | 'personal'>('')
  const [page, setPage] = useState(1)
  const [fr, setFr] = useState('')
  const [vi, setVi] = useState('')
  const entries = useQuery({
    queryKey: ['vocab-entries', q, level, source, page],
    queryFn: () => unwrap(api.GET('/api/vocab/entries', {
      params: { query: { q: q || undefined, level: level || undefined, source: source || undefined, page } },
    })),
  })
  const pages = entries.data && Math.max(1, Math.ceil(entries.data.total / 50))
  if (pages && page > pages) setPage(pages)
  const refresh = () => {
    for (const key of ['vocab-entries', 'vocab-review', 'vocab-themes']) {
      void qc.invalidateQueries({ queryKey: [key] })
    }
  }
  const add = useMutation({
    mutationFn: () => unwrap(api.POST('/api/vocab/personal', { body: { fr, vi } })),
    onSuccess: (created) => {
      setFr('')
      setVi('')
      void refresh()
      void api.POST('/api/vocab/personal/{entry_id}/audio', {
        params: { path: { entry_id: created.id } },
      }).then((res) => { if (!res.error) void refresh() }).catch(() => {})
    },
  })
  const edit = useMutation({
    mutationFn: (v: { id: string; vi: string }) =>
      unwrap(api.PATCH('/api/vocab/personal/{entry_id}', { params: { path: { entry_id: v.id } }, body: { vi: v.vi } })),
    onSuccess: () => void refresh(),
  })
  const synthAudio = useMutation({
    mutationFn: (id: string) =>
      unwrap(api.POST('/api/vocab/personal/{entry_id}/audio', { params: { path: { entry_id: id } } })),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ['vocab-entries'] })
      void qc.invalidateQueries({ queryKey: ['vocab-review'] })
    },
  })
  const remove = useMutation({
    mutationFn: async (id: string) => {
      const { response } = await api.DELETE('/api/vocab/personal/{entry_id}', { params: { path: { entry_id: id } } })
      if (!response.ok) throw new Error(`Không thể xoá từ (${response.status})`)
    },
    onSuccess: () => void refresh(),
  })

  function submit(event: FormEvent) {
    event.preventDefault()
    if (fr.trim()) add.mutate()
  }

  return (
    <>
      <form className="add-word" onSubmit={submit}>
        <input aria-label="Từ tiếng Pháp" className="fr" placeholder="Từ tiếng Pháp" value={fr} onChange={(e) => setFr(e.target.value)} lang="fr" />
        <input aria-label="Nghĩa tiếng Việt" placeholder="Nghĩa tiếng Việt" value={vi} onChange={(e) => setVi(e.target.value)} />
        <button type="submit" disabled={!fr.trim() || add.isPending} aria-busy={add.isPending}>Thêm vào sổ từ</button>
      </form>
      <div className="filters" onChange={() => setPage(1)}>
        <input aria-label="Tìm từ" placeholder="Tìm từ hoặc nghĩa" value={q} onChange={(e) => setQ(e.target.value)} />
        <select aria-label="Cấp độ" value={level} onChange={(e) => setLevel(e.target.value)}>
          <option value="">Mọi cấp độ</option>
          {['A1', 'A2', 'B1', 'B2', 'C1'].map((l) => <option key={l}>{l}</option>)}
        </select>
        <select aria-label="Nguồn" value={source} onChange={(e) => setSource(e.target.value as typeof source)}>
          <option value="">Tất cả</option>
          <option value="content">Bộ từ của app</option>
          <option value="personal">Từ của tôi</option>
        </select>
      </div>
      {entries.isPending && <PageSkeleton lines={5} />}
      {entries.error && <p role="alert" className="error">{entries.error.message}</p>}
      {add.error && <p role="alert" className="error">{add.error.message}</p>}
      {edit.error && <p role="alert" className="error">{edit.error.message}</p>}
      {synthAudio.error && <p role="alert" className="error">{synthAudio.error.message}</p>}
      {remove.error && <p role="alert" className="error">{remove.error.message}</p>}
      {entries.data && (
        <div className="toolbar mb-10">
          <span className="muted">{entries.data.total} từ</span>
          <div className="words-actions">
            <a
              className="button secondary small"
              href={`/api/vocab/export?format=tsv${source ? `&source=${source}` : ''}`}
              download
            >
              Xuất Anki (.tsv)
            </a>
            <a
              className="button secondary small"
              href={`/api/vocab/export?format=csv${source ? `&source=${source}` : ''}`}
              download
            >
              Xuất CSV
            </a>
          </div>
        </div>
      )}
      {pages && pages > 1 && (
        <div className="actions">
          <button type="button" className="secondary" disabled={page === 1} onClick={() => setPage(page - 1)}>Trang trước</button>
          <span aria-live="polite">Trang {page} / {pages}</span>
          <button type="button" className="secondary" disabled={page >= pages} onClick={() => setPage(page + 1)}>Trang sau</button>
        </div>
      )}
      <div className="table-scroll"><table className="words">
        <tbody>
          {entries.data?.items.map((e: VocabEntry) => (
            <tr key={e.id}>
              <td>
                <div className="fr">{e.fr}</div>
                {e.ipa && <div className="ipa">/{e.ipa}/</div>}
              </td>
              <td>
                {e.source === 'personal' ? (
                  <input aria-label={`Nghĩa của ${e.fr}`} defaultValue={e.vi} placeholder="Thêm nghĩa"
                    onBlur={(ev) => ev.target.value !== e.vi && edit.mutate({ id: e.id, vi: ev.target.value })} />
                ) : e.vi}
              </td>
              <td className="muted">{e.level}</td>
              <td>
                <div className="words-actions">
                  <button type="button" className="play" aria-label={`Nghe ${e.fr}`} title="Nghe"
                    onClick={() => speak(e.fr, e.human_audio?.url ?? e.audio_url)}>
                    <IconVolume2 size={15} />
                  </button>
                  {e.source === 'personal' && !e.audio_url && (
                    <button type="button" className="secondary small" disabled={synthAudio.isPending} aria-busy={synthAudio.isPending}
                      onClick={() => synthAudio.mutate(e.id)}>
                      Tạo giọng
                    </button>
                  )}
                  {e.source === 'personal' && (
                    <button type="button" className="link" disabled={remove.isPending} aria-busy={remove.isPending} onClick={() => remove.mutate(e.id)}>Xoá</button>
                  )}
                </div>
              </td>
            </tr>
          ))}
        </tbody>
      </table></div>
    </>
  )
}

export default function Vocab() {
  const [params, setParams] = useSearchParams()
  const selected = params.get('tab')
  const tab = selected === 'new' || selected === 'book' ? selected : 'review'
  const setTab = (id: Tab) => setParams(id === 'review' ? {} : { tab: id }, { replace: true })
  const tabs: { id: Tab; label: string }[] = [
    { id: 'review', label: 'Ôn tập' }, { id: 'new', label: 'Từ mới' }, { id: 'book', label: 'Sổ từ' },
  ]
  return (
    <>
      <h1><SkillMark kind="vocab" />Từ vựng</h1>
      <div className="tabs" role="tablist">
        {tabs.map((t) => (
          <button key={t.id} type="button" role="tab" aria-selected={tab === t.id}
            className={tab === t.id ? 'tab active' : 'tab'} onClick={() => setTab(t.id)}>
            {t.label}
          </button>
        ))}
      </div>
      {tab === 'review' && <Review />}
      {tab === 'new' && <NewWords onLearned={() => setTab('review')} />}
      {tab === 'book' && <WordBook key={params.get('q') ?? ''} initialQuery={params.get('q') ?? ''} />}
    </>
  )
}
