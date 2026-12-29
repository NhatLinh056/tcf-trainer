import { useEffect, useRef, useState } from 'react'
import { IconPause, IconPlay, IconRotateCcw } from './Icons'

const SPEEDS = [0.75, 0.9, 1, 1.15] as const
const SPEED_KEY = 'tcf_audio_speed'

function readSavedSpeed(): number {
  try {
    const raw = Number(localStorage.getItem(SPEED_KEY))
    return (SPEEDS as readonly number[]).includes(raw) ? raw : 1
  } catch {
    return 1
  }
}

interface Props {
  src: string | null | undefined
  mode: 'exam' | 'practice'
  /** Practice mode: each change of this number replays the audio from the start. */
  replay?: number
}

function formatTime(seconds: number): string {
  if (!Number.isFinite(seconds) || seconds < 0) return '0:00'
  const total = Math.floor(seconds)
  return `${Math.floor(total / 60)}:${String(total % 60).padStart(2, '0')}`
}

/** Exam mode: one listen, like the real test. Practice mode: pause, seek, replay and slow speed. */
export default function AudioPlayer(props: Props) {
  return <Player key={props.src} {...props} />
}

function Player({ src, mode, replay = 0 }: Props) {
  const audio = useRef<HTMLAudioElement>(null)
  const [state, setState] = useState<'idle' | 'playing' | 'paused' | 'played'>('idle')
  const [error, setError] = useState<string | null>(null)
  const [time, setTime] = useState(0)
  const [duration, setDuration] = useState(0)
  const [speed, setSpeed] = useState<number>(() => (mode === 'practice' ? readSavedSpeed() : 1))

  useEffect(() => {
    if (!audio.current) return
    audio.current.playbackRate = mode === 'exam' ? 1 : speed
    audio.current.preservesPitch = true
  }, [speed, mode, src])

  function chooseSpeed(next: number) {
    setSpeed(next)
    try {
      localStorage.setItem(SPEED_KEY, String(next))
    } catch {
      // Ignore storage failures in restricted browsing modes.
    }
  }

  useEffect(() => {
    const el = audio.current
    if (!replay || mode !== 'practice' || !el) return
    setError(null)
    el.currentTime = 0
    setTime(0)
    setState('playing')
    const p = el.play()
    if (p && typeof p.catch === 'function') {
      p.catch(() => {
        setState('idle')
        setError('Không phát được âm thanh, bấm thử lại.')
      })
    }
  }, [replay, mode])

  if (!src) {
    return (
      <p className="notice">
        Chưa có âm thanh cho bài này. Chạy <code>scripts/import.ps1</code> để tạo giọng đọc.
      </p>
    )
  }

  const locked = mode === 'exam' && state !== 'idle'
  const label = state === 'idle'
    ? 'Nghe'
    : mode === 'exam'
      ? 'Đã nghe'
      : state === 'playing'
        ? 'Đang phát…'
        : state === 'paused'
          ? 'Tiếp tục'
          : 'Nghe lại'

  function play() {
    const el = audio.current
    if (!el) return
    setError(null)
    if (state !== 'paused') {
      el.currentTime = 0
      setTime(0)
    }
    setState('playing')
    const p = el.play()
    if (p && typeof p.catch === 'function') {
      p.catch(() => {
        setState('idle')
        setError('Không phát được âm thanh, bấm thử lại.')
      })
    }
  }

  function pause() {
    const el = audio.current
    if (!el) return
    el.pause()
    setState('paused')
  }

  function rewind() {
    const el = audio.current
    if (!el) return
    const next = Math.max(0, el.currentTime - 5)
    el.currentTime = next
    setTime(next)
  }

  function seek(value: number) {
    const el = audio.current
    if (!el) return
    el.currentTime = value
    setTime(value)
  }

  return (
    <div className="audio audio-bar">
      <audio
        ref={audio}
        src={src}
        preload="auto"
        onLoadedMetadata={(e) => setDuration(e.currentTarget.duration || 0)}
        onTimeUpdate={(e) => setTime(e.currentTarget.currentTime || 0)}
        onEnded={() => {
          setState('played')
          if (audio.current?.duration) setTime(audio.current.duration)
        }}
        onError={() => {
          setState('idle')
          setError('Không tải được file âm thanh.')
        }}
      />
      <button type="button" className="button-icon" onClick={play} disabled={locked || state === 'playing'}>
        <IconPlay size={14} />
        <span>{label}</span>
      </button>
      <span className={state === 'playing' ? 'sound-bars on' : 'sound-bars'} aria-hidden="true">
        <i /><i /><i /><i /><i />
      </span>
      {mode === 'practice' && state === 'playing' && (
        <button type="button" className="secondary button-icon" onClick={pause}>
          <IconPause size={14} />
          <span>Tạm dừng</span>
        </button>
      )}
      {mode === 'practice' && (state === 'playing' || state === 'paused') && (
        <button type="button" className="secondary button-icon" onClick={rewind}>
          <IconRotateCcw size={14} />
          <span>-5s</span>
        </button>
      )}
      {mode === 'practice' && duration > 0 && (
        <>
          <input
            type="range"
            className="audio-seek"
            aria-label="Vị trí âm thanh"
            min={0}
            max={duration}
            step={0.1}
            value={Math.min(time, duration)}
            onChange={(e) => seek(Number(e.target.value))}
          />
          <span className="audio-time">{formatTime(time)} / {formatTime(duration)}</span>
        </>
      )}
      {mode === 'practice' && (
        <div className="speed-group" role="group" aria-label="Tốc độ phát">
          {SPEEDS.map((s) => (
            <button
              key={s}
              type="button"
              className={speed === s ? 'chip active' : 'chip'}
              aria-pressed={speed === s}
              onClick={() => chooseSpeed(s)}
            >
              {s}×
            </button>
          ))}
        </div>
      )}
      {mode === 'exam' && state === 'idle' && !error && <span className="hint">Chỉ được nghe một lần.</span>}
      {error && <span role="alert" className="error">{error}</span>}
    </div>
  )
}
