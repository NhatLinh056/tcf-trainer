import { useState } from 'react'
import type { VocabEntry } from '../api/types'
import { speak } from '../lib/french'
import { licenceInfo } from '../lib/licence'

const RATINGS = [
  { value: 1, label: 'Quên', hint: 'ôn lại ngay' },
  { value: 2, label: 'Khó', hint: '' },
  { value: 3, label: 'Nhớ', hint: '' },
  { value: 4, label: 'Dễ', hint: 'để lâu hơn' },
]

const POS: Record<string, string> = {
  noun: 'danh từ', verb: 'động từ', adj: 'tính từ', adv: 'trạng từ', expr: 'thành ngữ', other: '',
}

export default function Flashcard({ entry, onRate }: { entry: VocabEntry; onRate: (rating: number) => void }) {
  const [flipped, setFlipped] = useState(false)
  const meta = [POS[entry.pos], entry.gender === 'm' ? 'giống đực' : entry.gender === 'f' ? 'giống cái' : '']
    .filter(Boolean).join(', ')

  return (
    <article className="card">
      <div className="card-front">
        <p className="card-word fr">{entry.fr}</p>
        <div className="card-listen">
          <button type="button" className="secondary" onClick={() => speak(entry.fr, entry.audio_url)}>Nghe phát âm</button>
          {entry.human_audio && (
            <button type="button" className="secondary" onClick={() => speak(entry.fr, entry.human_audio?.url)}>
              Giọng người thật
            </button>
          )}
        </div>
        {entry.human_audio && <SpeakerCredit {...entry.human_audio} />}
      </div>
      {!flipped ? (
        <div className="actions">
          <button type="button" onClick={() => setFlipped(true)} autoFocus>Lật thẻ</button>
        </div>
      ) : (
        <>
          <div className="card-back">
            <p className="card-meaning">{entry.vi || <em className="muted">Chưa có nghĩa. Bổ sung trong Sổ từ.</em>}</p>
            {meta && <p className="hint">{meta}</p>}
            {entry.example_fr && <p className="fr example">{entry.example_fr}</p>}
            {entry.example_vi && <p className="muted">{entry.example_vi}</p>}
          </div>
          <div className="ratings" role="group" aria-label="Bạn nhớ từ này thế nào?">
            {RATINGS.map((r) => (
              <button key={r.value} type="button" className={r.value === 1 ? 'secondary danger' : 'secondary'}
                onClick={() => onRate(r.value)}>
                {r.label}{r.hint && <span className="hint"> {r.hint}</span>}
              </button>
            ))}
          </div>
        </>
      )}
    </article>
  )
}

function SpeakerCredit({ author, licence }: { author: string; licence: string }) {
  const { name, url } = licenceInfo(licence)
  return (
    <p className="hint credit">
      Giọng đọc: {author}, Lingua Libre ({url ? <a href={url} target="_blank" rel="noreferrer">{name}</a> : name})
    </p>
  )
}
