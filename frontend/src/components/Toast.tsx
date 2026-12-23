import { createContext, type ReactNode, useCallback, useContext, useEffect, useRef, useState } from 'react'
import { IconCheckCircle, IconX } from './Icons'

export type ToastTone = 'info' | 'ok' | 'warn'

interface ToastItem {
  id: number
  message: string
  tone: ToastTone
}

interface ToastContextValue {
  showToast: (message: string, tone?: ToastTone) => void
}

const NOOP_TOAST: ToastContextValue = {
  showToast: () => {},
}

const ToastContext = createContext<ToastContextValue>(NOOP_TOAST)

const DISMISS_MS = 2800
const MAX_TOASTS = 3

export function ToastProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<ToastItem[]>([])
  const nextId = useRef(1)
  const timers = useRef<Map<number, number>>(new Map())

  const dismiss = useCallback((id: number) => {
    const timer = timers.current.get(id)
    if (timer !== undefined) {
      window.clearTimeout(timer)
      timers.current.delete(id)
    }
    setItems((prev) => prev.filter((item) => item.id !== id))
  }, [])

  const showToast = useCallback((message: string, tone: ToastTone = 'ok') => {
    const id = nextId.current++
    setItems((prev) => [...prev.slice(-(MAX_TOASTS - 1)), { id, message, tone }])
    const timer = window.setTimeout(() => {
      timers.current.delete(id)
      setItems((prev) => prev.filter((item) => item.id !== id))
    }, DISMISS_MS)
    timers.current.set(id, timer)
  }, [])

  useEffect(() => {
    const active = timers.current
    return () => {
      for (const timer of active.values()) window.clearTimeout(timer)
      active.clear()
    }
  }, [])

  return (
    <ToastContext.Provider value={{ showToast }}>
      {children}
      <div className="toast-stack" role="status" aria-live="polite" aria-atomic="false">
        {items.map((item) => (
          <div key={item.id} className={`toast toast-${item.tone}`}>
            {item.tone === 'ok' && <IconCheckCircle size={15} className="toast-icon" />}
            <span className="toast-msg">{item.message}</span>
            <button
              type="button"
              className="toast-close"
              aria-label="Đóng thông báo"
              onClick={() => dismiss(item.id)}
            >
              <IconX size={13} />
            </button>
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  )
}

// oxlint-disable-next-line react/only-export-components
export function useToast(): ToastContextValue {
  return useContext(ToastContext)
}
