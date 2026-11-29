import {
  createContext,
  useContext,
  useMemo,
  useState,
  type ReactNode,
} from 'react'
import type { Preferences, RecommendResponse } from '../types'

type RecommendationContextValue = {
  prefs: Preferences | null
  result: RecommendResponse | null
  error: string | null
  setPrefs: (prefs: Preferences | null) => void
  setResult: (result: RecommendResponse | null) => void
  setError: (error: string | null) => void
  clearResult: () => void
}

const RecommendationContext = createContext<RecommendationContextValue | null>(
  null,
)

export function RecommendationProvider({ children }: { children: ReactNode }) {
  const [prefs, setPrefs] = useState<Preferences | null>(null)
  const [result, setResult] = useState<RecommendResponse | null>(null)
  const [error, setError] = useState<string | null>(null)

  const value = useMemo(
    () => ({
      prefs,
      result,
      error,
      setPrefs,
      setResult,
      setError,
      clearResult: () => {
        setResult(null)
        setError(null)
      },
    }),
    [prefs, result, error],
  )

  return (
    <RecommendationContext.Provider value={value}>
      {children}
    </RecommendationContext.Provider>
  )
}

export function useRecommendation() {
  const ctx = useContext(RecommendationContext)
  if (!ctx) {
    throw new Error('useRecommendation must be used within RecommendationProvider')
  }
  return ctx
}
