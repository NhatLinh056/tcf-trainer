import { useEffect, useRef } from 'react'

interface KeyLike { key: string; repeat: boolean }

/** Recognises a lone Ctrl press: Ctrl down then up, with no other key in between.
 *  Ctrl used as a modifier (Ctrl+C, Ctrl+V…) is not a tap. */
export function ctrlTapTracker() {
  let armed = false
  return {
    down(e: KeyLike) {
      if (e.key === 'Control') armed = !e.repeat
      else armed = false
    },
    up(e: KeyLike): boolean {
      const tap = e.key === 'Control' && armed
      armed = false
      return tap
    },
  }
}

/** Call ``onTap`` on each lone Ctrl tap anywhere in the window. */
export function useCtrlTap(onTap: () => void) {
  const callback = useRef(onTap)
  useEffect(() => { callback.current = onTap })
  useEffect(() => {
    const tracker = ctrlTapTracker()
    const down = (e: KeyboardEvent) => tracker.down(e)
    const up = (e: KeyboardEvent) => { if (tracker.up(e)) callback.current() }
    const reset = () => tracker.up({ key: '', repeat: false })
    window.addEventListener('keydown', down)
    window.addEventListener('keyup', up)
    window.addEventListener('blur', reset)
    return () => {
      window.removeEventListener('keydown', down)
      window.removeEventListener('keyup', up)
      window.removeEventListener('blur', reset)
    }
  }, [])
}
