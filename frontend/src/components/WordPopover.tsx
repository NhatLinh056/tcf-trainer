import { useMutation, useQuery } from '@tanstack/react-query'
import { api, unwrap } from '../api/client'

interface Props {
  word: string
  onClose: () => void
}

export default function WordPopover({ word, onClose }: Props) {
  const lookup = useQuery({
    queryKey: ['lookup', word],
    queryFn: () => unwrap(api.GET('/api/vocab/lookup', { params: { query: { word } } })),
  })
  const add = useMutation({
    mutationFn: () => unwrap(api.POST('/api/vocab/personal', { body: { fr: word, vi: '' } })),
  })

  return (
    <div className="popover" role="dialog" aria-label={`Nghĩa của ${word}`}>
      <div className="popover-head">
        <strong className="fr">{word}</strong>
        <button type="button" className="link" onClick={onClose}>Đóng</button>
      </div>
      {lookup.isLoading && <p className="muted">Đang tra…</p>}
      {lookup.data && lookup.data.length > 0 && (
        <ul className="plain">
          {lookup.data.map((e) => (
            <li key={e.id}><span className="fr">{e.fr}</span>: {e.vi || <em className="muted">chưa có nghĩa</em>}</li>
          ))}
        </ul>
      )}
      {lookup.data && lookup.data.length === 0 && (
        <>
          <p className="muted">Từ này chưa có trong từ điển của app.</p>
          {add.isSuccess ? (
            <p>Đã thêm vào sổ từ. Bổ sung nghĩa trong mục Từ vựng.</p>
          ) : (
            <button type="button" className="secondary" onClick={() => add.mutate()} disabled={add.isPending}>
              Thêm vào sổ từ
            </button>
          )}
        </>
      )}
    </div>
  )
}
