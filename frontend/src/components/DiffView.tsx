import type { TokenResult } from '../api/types'

/** The typed sentence compared word by word with the expected one. */
export default function DiffView({ tokens }: { tokens: TokenResult[] }) {
  return (
    <p className="diff fr" aria-label="Kết quả từng từ">
      {tokens.map((t, i) => {
        const gap = i > 0 ? ' ' : ''
        switch (t.status) {
          case 'correct':
            return <span key={i}>{gap}<span className="tok correct">{t.expected}</span></span>
          case 'wrong':
            return (
              <span key={i}>{gap}<span className="tok wrong" title={`Bạn gõ: ${t.typed}`}>
                <s>{t.typed}</s> <ins>{t.expected}</ins>
              </span></span>
            )
          case 'missing':
            return <span key={i}>{gap}<ins className="tok missing" title="Bạn bỏ sót">{t.expected}</ins></span>
          default:
            return <span key={i}>{gap}<s className="tok extra" title="Từ thừa">{t.typed}</s></span>
        }
      })}
    </p>
  )
}
