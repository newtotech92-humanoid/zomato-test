import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { recommend } from '../api/client'
import { useRecommendation } from '../context/RecommendationContext'
import { budgetLabel, titleCase } from '../lib/format'

export function LoadingPage() {
  const navigate = useNavigate()
  const { prefs, setResult, setError } = useRecommendation()
  const [step, setStep] = useState(1)

  useEffect(() => {
    if (!prefs) {
      navigate('/find', { replace: true })
      return
    }

    const controller = new AbortController()
    const timer = window.setTimeout(() => setStep(2), 1800)

    ;(async () => {
      try {
        const payload = await recommend(prefs, controller.signal)
        setError(null)
        setResult(payload)
        navigate('/results', { replace: true })
      } catch (err) {
        if ((err as Error).name === 'AbortError') return
        setResult(null)
        setError(
          err instanceof Error
            ? err.message
            : 'Could not reach the recommendation service. Is the API server running?',
        )
        navigate('/results', { replace: true })
      }
    })()

    return () => {
      controller.abort()
      window.clearTimeout(timer)
    }
  }, [prefs, navigate, setError, setResult])

  if (!prefs) return null

  return (
    <section className="view is-active" aria-label="Loading matches" aria-busy="true">
      <div className="page loading-page">
        <div className="loading-status">
          <div className="eyebrow-pill">
            <span className="pulse-dot" />
            Platewise Live Scout
          </div>
          <h1 className="display compact">Finding good matches…</h1>
          <p className="lede center">
            Looking for spots in <strong>{prefs.location}</strong> matching{' '}
            <strong>{budgetLabel(prefs.budget)}</strong>
            {prefs.cuisine ? (
              <>
                {' '}
                and <strong>{titleCase(prefs.cuisine)}</strong>
              </>
            ) : null}
            .
          </p>
        </div>

        <div className="loading-pulse" aria-hidden="true">
          <div className="pulse-ring" />
          <div className="pulse-disc">
            <span className="material-symbols-outlined">restaurant</span>
          </div>
        </div>

        <ol className="status-pipeline">
          <li className="pipeline-step is-done">
            <span className="step-icon">
              <span className="material-symbols-outlined">check</span>
            </span>
            <span className="step-label">Filtering by budget &amp; locality…</span>
            <span className="step-state">Completed</span>
          </li>
          <li className={`pipeline-step ${step >= 2 ? 'is-done' : 'is-active'}`}>
            <span className="step-icon">
              {step >= 2 ? (
                <span className="material-symbols-outlined">check</span>
              ) : (
                <span className="step-dot" />
              )}
            </span>
            <span className="step-label">Checking ratings &amp; cuisine fit…</span>
            <span className="step-state">{step >= 2 ? 'Completed' : 'Active'}</span>
          </li>
          <li className={`pipeline-step ${step >= 2 ? 'is-active' : 'is-queued'}`}>
            <span className="step-icon">
              {step >= 2 ? <span className="step-dot" /> : <span className="step-dot muted" />}
            </span>
            <span className="step-label">Writing plain-language reasons…</span>
            <span className="step-state">{step >= 2 ? 'Finalizing' : 'Queued'}</span>
          </li>
        </ol>

        <div className="skeleton-grid" aria-hidden="true">
          <div className="skeleton-card">
            <div className="shimmer" />
          </div>
          <div className="skeleton-card">
            <div className="shimmer" />
          </div>
          <div className="skeleton-card">
            <div className="shimmer" />
          </div>
        </div>
      </div>
    </section>
  )
}
