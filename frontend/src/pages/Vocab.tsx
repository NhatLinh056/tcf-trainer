import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { type FormEvent, useState } from 'react'
import { api, unwrap } from '../api/client'
import { useToday } from '../api/hooks'
import type { VocabEntry } from '../api/types'
import Flashcard from '../components/Flashcard'
import ListenType from '../components/ListenType'
import { localDay } from '../lib/today'

type Tab = 'review' | 'new' | 'book'

function Review() {
  const qc = useQueryClient()
  const [listen, setListen] = useState(false)
  const [doneIds, setDoneIds] = useState<string[]>([])
  const queue = useQuery({ queryKey: ['vocab-review'], queryFn: () => unwrap(api.GET('/api/vocab/review')) })
  const rate = useMutation({
    mutationFn: (v: { entry_id: string; rating: number }) =>
      unwrap(api.POST('/api/vocab/review', { body: { ...v, day: localDay() } })),
    onSuccess: (_d, v) => {
      setDoneIds((ids) => [...ids, v.entry_id])
      void qc.invalidateQueries({ queryKey: ['today'] })
    },
  })

  if (!queue.data) return <p className="muted">Đang tải…</p>
  const remaining = queue.data.filter((c) => !doneIds.includes(c.entry.id))
  const current = remaining[0]

  return (
    <>
      <div className="toolbar">
        <span className="counter">{remaining.length} thẻ đến hạn</span>
        <label className="field inline" style={{ margin: 0 }}>
          <input type="checkbox" checked={listen} onChange={(e) => setListen(e.target.checked)} />
          Nghe rồi gõ
        </label>
      </div>
      {current ? (
        listen ? (
          <ListenType key={current.entry.id} entry={current.entry}
            onResult={(ok) => rate.mutate({ entry_id: current.entry.id, rating: ok ? 3 : 1 })} />
        ) : (
          <Flashcard key={current.entry.id} entry={current.entry}
            onRate={(rating) => rate.mutate({ entry_id: current.entry.id, rating })} />
        )
      ) : (
        <div className="done-box">
          <p>Hết thẻ đến hạn. Thẻ bạn chọn "Quên" sẽ quay lại sau vài phút.</p>
          <button type="button" className="secondary" onClick={() => { setDoneIds([]); void queue.refetch() }}>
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

  if (!task) return <p className="muted">Đang tải…</p>
  const pending = task.planned - task.done
  return (
    <div>
      <p className="page-intro">
        Từ mới được chọn theo trình độ của bạn. Bấm học để đưa chúng vào phần ôn tập, rồi lật thẻ
        từng từ.
      </p>
      <div className="actions">
        {task.item_ids.length > 0 && pending > 0 && (
          <button type="button" onClick={() => learn.mutate(task.item_ids)} disabled={learn.isPending}>
            Học {task.item_ids.length} từ mới hôm nay
          </button>
        )}
        <button type="button" className="secondary" onClick={() => more.mutate()} disabled={more.isPending}>
          Học thêm 10 từ
        </button>
      </div>
      {(learn.error ?? more.error) && <p className="error">{(learn.error ?? more.error)?.message}</p>}
    </div>
  )
}

function WordBook() {
  const qc = useQueryClient()
  const [q, setQ] = useState('')
  const [level, setLevel] = useState('')
  const [source, setSource] = useState<'' | 'content' | 'personal'>('')
  const [fr, setFr] = useState('')
  const [vi, setVi] = useState('')
  const entries = useQuery({
    queryKey: ['vocab-entries', q, level, source],
    queryFn: () => unwrap(api.GET('/api/vocab/entries', {
      params: { query: { q: q || undefined, level: level || undefined, source: source || undefined } },
    })),
  })
  const refresh = () => qc.invalidateQueries({ queryKey: ['vocab-entries'] })
  const add = useMutation({
    mutationFn: () => unwrap(api.POST('/api/vocab/personal', { body: { fr, vi } })),
    onSuccess: () => { setFr(''); setVi(''); void refresh() },
  })
  const edit = useMutation({
    mutationFn: (v: { id: string; vi: string }) =>
      unwrap(api.PATCH('/api/vocab/personal/{entry_id}', { params: { path: { entry_id: v.id } }, body: { vi: v.vi } })),
    onSuccess: () => void refresh(),
  })
  const remove = useMutation({
    mutationFn: (id: string) => api.DELETE('/api/vocab/personal/{entry_id}', { params: { path: { entry_id: id } } }),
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
        <button type="submit" disabled={!fr.trim() || add.isPending}>Thêm vào sổ từ</button>
      </form>
      <div className="filters">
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
      {entries.data && <p className="muted">{entries.data.total} từ</p>}
      <table className="words">
        <tbody>
          {entries.data?.items.map((e: VocabEntry) => (
            <tr key={e.id}>
              <td className="fr">{e.fr}</td>
              <td>
                {e.source === 'personal' ? (
                  <input aria-label={`Nghĩa của ${e.fr}`} defaultValue={e.vi} placeholder="Thêm nghĩa"
                    onBlur={(ev) => ev.target.value !== e.vi && edit.mutate({ id: e.id, vi: ev.target.value })} />
                ) : e.vi}
              </td>
              <td className="muted">{e.level}</td>
              <td>
                {e.source === 'personal' && (
                  <button type="button" className="link" onClick={() => remove.mutate(e.id)}>Xoá</button>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </>
  )
}

export default function Vocab() {
  const [tab, setTab] = useState<Tab>('review')
  const tabs: { id: Tab; label: string }[] = [
    { id: 'review', label: 'Ôn tập' }, { id: 'new', label: 'Từ mới' }, { id: 'book', label: 'Sổ từ' },
  ]
  return (
    <>
      <h1>Từ vựng</h1>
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
      {tab === 'book' && <WordBook />}
    </>
  )
}
