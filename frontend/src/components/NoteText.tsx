/** Lesson text as written in the content packs: plain lines, and lines starting with "•" for
 *  rules. A short lead-in before the first colon ("Cấu trúc: …") is set in bold. */
const LEAD_MAX = 32

function Line({ text }: { text: string }) {
  const at = text.indexOf(': ')
  if (at > 0 && at <= LEAD_MAX) {
    return <><strong>{text.slice(0, at)}</strong>{text.slice(at)}</>
  }
  return <>{text}</>
}

type Block = { kind: 'p'; text: string } | { kind: 'ul'; items: string[] }

function blocks(text: string): Block[] {
  const out: Block[] = []
  for (const raw of text.split('\n')) {
    const line = raw.trim()
    if (!line) continue
    const bullet = /^[•\-*]\s+/.exec(line)
    if (bullet) {
      const last = out[out.length - 1]
      const item = line.slice(bullet[0].length)
      if (last?.kind === 'ul') last.items.push(item)
      else out.push({ kind: 'ul', items: [item] })
    } else {
      out.push({ kind: 'p', text: line })
    }
  }
  return out
}

export default function NoteText({ text }: { text: string }) {
  return (
    <div className="note-text">
      {blocks(text).map((b, i) =>
        b.kind === 'p' ? (
          <p key={i}>{b.text}</p>
        ) : (
          <ul key={i}>
            {b.items.map((item, j) => <li key={j}><Line text={item} /></li>)}
          </ul>
        ),
      )}
    </div>
  )
}
