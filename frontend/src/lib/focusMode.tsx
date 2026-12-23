import { createContext, type ReactNode, useCallback, useContext, useState } from 'react'
import { useLocation } from 'react-router-dom'

interface FocusModeContextValue {
  focused: boolean
  setFocused: (v: boolean) => void
  toggleFocused: () => void
}

const NOOP_FOCUS: FocusModeContextValue = {
  focused: false,
  setFocused: () => {},
  toggleFocused: () => {},
}

const FocusModeContext = createContext<FocusModeContextValue>(NOOP_FOCUS)

export function FocusModeProvider({ children }: { children: ReactNode }) {
  const { pathname } = useLocation()
  const [state, setState] = useState<{ path: string; active: boolean }>({ path: pathname, active: false })

  // Derived active state automatically clears when navigating to another route.
  const focused = state.path === pathname && state.active

  const setFocused = useCallback((v: boolean) => {
    setState({ path: pathname, active: v })
  }, [pathname])

  const toggleFocused = useCallback(() => {
    setState((prev) => ({
      path: pathname,
      active: prev.path === pathname ? !prev.active : true,
    }))
  }, [pathname])

  return (
    <FocusModeContext.Provider value={{ focused, setFocused, toggleFocused }}>
      {children}
    </FocusModeContext.Provider>
  )
}

// oxlint-disable-next-line react/only-export-components
export function useFocusMode(): FocusModeContextValue {
  return useContext(FocusModeContext)
}
