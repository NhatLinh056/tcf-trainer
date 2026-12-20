import { useEffect, useRef, useState } from 'react'

interface Props {
  src: string | null | undefined
  mode: 'exam' | 'practice'
  /** Practice mode: each change of this number replays the audio from the start. */
  replay?: number
}

/** Exam mode: one listen, like the real test. Practice mode: replay and slow speed. */
export default function AudioPlayer(props: Props) {
  return <Player key={props.src} {...props} />
}

function Player({ src, mode, replay = 0 }: Props) {
  const audio = useRef<HTMLAudioElement>(null)
  const [state, setState] = useState<'idle' | 'playing' | 'played'>('idle')
  const [slow, setSlow] = useState(false)

  useEffect(() => {
    if (!audio.current) return
    audio.current.playbackRate = slow ? 0.8 : 1
    audio.current.preservesPitch = true
  }, [slow, src])

  useEffect(() => {
    const el = audio.current
    if (!replay || mode !== 'practice' || !el) return
    el.currentTime = 0
    setState('playing')
    void el.play()
  }, [replay, mode])

  if (!src) {
    return (
      <p className="notice">
        Chưa có âm thanh cho bài này. Chạy <code>scripts/import.ps1</code> để tạo giọng đọc.
      </p>
    )
  }

  const locked = mode === 'exam' && state !== 'idle'
  const label = state === 'idle' ? 'Nghe' : mode === 'exam' ? 'Đã nghe' : state === 'playing' ? 'Đang phát…' : 'Nghe lại'

  function play() {
    const el = audio.current
    if (!el) return
    el.currentTime = 0
    setState('playing')
    void el.play()
  }

  return (
    <div className="audio">
      <audio ref={audio} src={src} preload="auto" onEnded={() => setState('played')} />
      <button type="button" onClick={play} disabled={locked || state === 'playing'}>
        {label}
      </button>
      {mode === 'practice' && (
        <button type="button" className="secondary" onClick={() => setSlow((s) => !s)}>
          {slow ? 'Bình thường' : 'Chậm 0.8×'}
        </button>
      )}
      {mode === 'exam' && state === 'idle' && <span className="hint">Chỉ được nghe một lần.</span>}
    </div>
  )
}
