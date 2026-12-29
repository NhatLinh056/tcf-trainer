import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import { api, unwrap } from '../api/client'
import { formatVerbInfo, normalizeFr, speak } from '../lib/french'
import { localDay } from '../lib/today'
import { useToast } from './Toast'
import { IconVolume2, IconX } from './Icons'

const POS_VI: Record<string, string> = {
  noun: 'danh từ', verb: 'động từ', adj: 'tính từ', adv: 'trạng từ',
}

interface Props {
  word: string
  onClose: () => void
}

export default function WordPopover({ word, onClose }: Props) {
  const qc = useQueryClient()
  const { showToast } = useToast()
  const ref = useRef<HTMLDivElement>(null)
  const [addedIds, setAddedIds] = useState<string[]>([])
  const [customVi, setCustomVi] = useState('')

  useLayoutEffect(() => {
    const el = ref.current
    const wrap = el?.closest('.word-wrap')
    if (!el || !wrap) return
    if (window.innerWidth <= 640) {
      el.style.position = ''
      el.style.top = ''
      el.style.left = ''
      el.style.right = ''
      el.style.bottom = ''
      el.style.width = ''
      el.classList.remove('flip-up')
      return
    }
    const anchor = wrap.getBoundingClientRect()
    // jsdom reports all zeros; keep default CSS positioning in tests.
    if (anchor.width === 0 && anchor.height === 0) return

    const popW = Math.min(310, window.innerWidth - 24)
    const estH = Math.max(180, el.offsetHeight || 220)
    const left = Math.max(12, Math.min(anchor.left, window.innerWidth - popW - 12))
    const spaceBelow = window.innerHeight - anchor.bottom - 12
    const spaceAbove = anchor.top - 12
    const openUp = spaceBelow < estH && spaceAbove > spaceBelow
    const top = openUp
      ? Math.max(12, anchor.top - estH - 8)
      : Math.min(window.innerHeight - 100, anchor.bottom + 8)

    el.classList.toggle('flip-up', openUp)
    el.style.position = 'fixed'
    el.style.top = `${top}px`
    el.style.left = `${left}px`
    el.style.right = 'auto'
    el.style.bottom = 'auto'
    el.style.width = `${popW}px`
  }, [word])

  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      if (e.key === 'Escape') onClose()
    }
    function onPointerDown(e: PointerEvent) {
      const target = e.target as Node | null
      if (!target) return
      if (ref.current?.contains(target)) return
      const wrap = ref.current?.closest('.word-wrap')
      if (wrap && !wrap.contains(target)) {
        onClose()
      }
    }
    window.addEventListener('keydown', onKey)
    window.addEventListener('pointerdown', onPointerDown)
    return () => {
      window.removeEventListener('keydown', onKey)
      window.removeEventListener('pointerdown', onPointerDown)
    }
  }, [onClose])

  const lookup = useQuery({
    queryKey: ['lookup', word],
    queryFn: () => unwrap(api.GET('/api/vocab/lookup', { params: { query: { word } } })),
  })
  const lexicon = useQuery({
    queryKey: ['lexicon', word],
    queryFn: () => unwrap(api.GET('/api/vocab/lexicon', { params: { query: { word } } })),
    retry: false,
  })
  const lex = lexicon.data ?? null
  const saveWord = lex?.suggested_fr || word
  const meta = lex ? [
    lex.pos ? POS_VI[lex.pos] : '',
    lex.gender === 'm' ? 'giống đực' : lex.gender === 'f' ? 'giống cái' : '',
    lex.level,
    formatVerbInfo(lex.verb_info) ?? '',
  ].filter(Boolean).join(' · ') : ''
  const showLemma = Boolean(lex && normalizeFr(lex.lemma) !== normalizeFr(word))

  const learn = useMutation({
    mutationFn: (entryId: string) =>
      unwrap(api.POST('/api/vocab/learn', {
        body: { count: 1, day: localDay(), entry_ids: [entryId] },
      })),
    onSuccess: (_data, entryId) => {
      setAddedIds((ids) => (ids.includes(entryId) ? ids : [...ids, entryId]))
      showToast('Đã thêm vào ôn tập', 'ok')
      for (const key of ['vocab-review', 'vocab-themes', 'today']) {
        void qc.invalidateQueries({ queryKey: [key] })
      }
    },
  })
  const add = useMutation({
    mutationFn: () => unwrap(api.POST('/api/vocab/personal', { body: { fr: saveWord, vi: customVi.trim() } })),
    onSuccess: (created) => {
      showToast('Đã thêm vào sổ từ', 'ok')
      for (const key of ['vocab-entries', 'vocab-review', 'today']) {
        void qc.invalidateQueries({ queryKey: [key] })
      }
      void qc.invalidateQueries({ queryKey: ['lookup', word] })
      void api.POST('/api/vocab/personal/{entry_id}/audio', {
        params: { path: { entry_id: created.id } },
      }).catch(() => {})
    },
  })

  return (
    <>
      <div className="popover-backdrop" aria-hidden="true" onClick={onClose} />
      <div
        ref={ref}
        className="popover"
        role="dialog"
        aria-label={`Nghĩa của ${word}`}
      >
        <div className="popover-head">
          <strong className="fr">{word}</strong>
          <button type="button" className="icon-btn" aria-label="Đóng" onClick={onClose}><IconX size={16} /></button>
        </div>
        {lex && (
          <div className="lex-block">
            {lex.ipa && <div className="ipa">/{lex.ipa}/</div>}
            {meta && <div className="lex-meta">{meta}</div>}
            {showLemma && (
              <div className="lex-meta">
                Từ gốc: <span className="fr">{lex.suggested_fr}</span>
                {lex.lemma_ipa && lex.lemma_ipa !== lex.ipa && (
                  <span className="ipa"> /{lex.lemma_ipa}/</span>
                )}
              </div>
            )}
          </div>
        )}
        {lookup.isLoading && <p className="muted">Đang tra…</p>}
        {lookup.error && <p role="alert" className="error">{lookup.error.message}</p>}
        {lookup.data && lookup.data.length > 0 && (
          <ul className="plain">
            {lookup.data.map((e) => (
              <li key={e.id} className="popover-entry">
                <div>
                  <span className="fr">{e.fr}</span>
                  {e.ipa && <span className="ipa"> /{e.ipa}/</span>}: {e.vi || <em className="muted">chưa có nghĩa</em>}
                </div>
                {e.example_fr && <div className="hint fr">{e.example_fr}</div>}
                <div className="popover-actions">
                  <button type="button" className="secondary small button-icon"
                    onClick={() => speak(e.fr, e.human_audio?.url ?? e.audio_url)}>
                    <IconVolume2 size={14} />
                    <span>Nghe</span>
                  </button>
                  {addedIds.includes(e.id) ? (
                    <span className="hint">Đã thêm vào ôn tập</span>
                  ) : (
                    <button type="button" className="secondary small"
                      disabled={learn.isPending} aria-busy={learn.isPending}
                      onClick={() => learn.mutate(e.id)}>
                      Thêm vào ôn tập
                    </button>
                  )}
                </div>
              </li>
            ))}
          </ul>
        )}
        {learn.error && <p role="alert" className="error">{learn.error.message}</p>}
        {lookup.data && lookup.data.length === 0 && (
          <>
            <p className="muted">Từ này chưa có trong từ điển của app.</p>
            {add.isSuccess ? (
              <p>Đã thêm vào sổ từ. Bổ sung nghĩa trong mục Từ vựng.</p>
            ) : (
              <>
                <input
                  type="text"
                  className="popover-vi-input"
                  aria-label="Nghĩa tiếng Việt (tuỳ chọn)"
                  placeholder="Nhập nghĩa tiếng Việt (tuỳ chọn)…"
                  value={customVi}
                  onChange={(e) => setCustomVi(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter' && !add.isPending) {
                      e.preventDefault()
                      add.mutate()
                    }
                  }}
                />
                <div className="popover-actions">
                  <button type="button" className="secondary small button-icon" onClick={() => speak(word)}>
                    <IconVolume2 size={14} />
                    <span>Nghe</span>
                  </button>
                  <button type="button" className="secondary small" onClick={() => add.mutate()} disabled={add.isPending} aria-busy={add.isPending}>
                    {saveWord === word ? 'Thêm vào sổ từ' : `Thêm « ${saveWord} » vào sổ từ`}
                  </button>
                </div>
              </>
            )}
            {add.error && <p role="alert" className="error">{add.error.message}</p>}
          </>
        )}
      </div>
    </>
  )
}
