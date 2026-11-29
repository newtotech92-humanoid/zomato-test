import { useMemo, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useRecommendation } from '../context/RecommendationContext'
import { budgetLabel, titleCase } from '../lib/format'
import type { Recommendation } from '../types'

export function ResultsPage() {
  const navigate = useNavigate()
  const { prefs, result, error, setError, clearResult } = useRecommendation()
  const [selectedIndex, setSelectedIndex] = useState(0)

  const recommendations = result?.recommendations ?? []
  const selected: Recommendation | null = recommendations[selectedIndex] ?? null

  const metaLine = useMemo(() => {
    if (!prefs) return ''
    return [
      prefs.location,
      budgetLabel(prefs.budget),
      prefs.cuisine ? titleCase(prefs.cuisine) : 'Any cuisine',
      prefs.min_rating > 0 ? `${prefs.min_rating}+ ★` : 'Any rating',
    ].join(' · ')
  }, [prefs])

  if (!prefs) {
    return (
      <section className="view is-active">
        <div className="page">
          <div className="state-card">
            <h2 className="headline">No preferences yet</h2>
            <p className="lede center">Set your preferences to get recommendations.</p>
            <Link className="btn btn-primary" to="/find">
              Find places
            </Link>
          </div>
        </div>
      </section>
    )
  }

  const heading = error
    ? 'Something went wrong'
    : recommendations.length
      ? `${recommendations.length} place${recommendations.length === 1 ? '' : 's'} that match your taste`
      : 'No matches yet'

  return (
    <section className="view is-active" aria-label="Recommendations">
      <div className="results-banner">
        <div className="page results-banner-inner">
          <div>
            <p className="section-kicker secondary">Live match · {prefs.location}</p>
            <h1 className="headline">{heading}</h1>
            <p className="results-meta-line">{metaLine}</p>
            {result?.used_fallback ? (
              <p className="fallback-note">
                Showing filter-ranked picks — AI explanations may be limited.
              </p>
            ) : null}
          </div>
          <button
            type="button"
            className="btn btn-ghost"
            onClick={() => navigate('/find')}
          >
            <span className="material-symbols-outlined">tune</span>
            Edit preferences
          </button>
        </div>
      </div>

      <div className="page">
        {error ? (
          <div className="state-card">
            <div className="state-icon error">
              <span className="material-symbols-outlined">cloud_off</span>
            </div>
            <p className="section-kicker error">Connection issue</p>
            <h2 className="headline">We couldn’t reach the recommendation service</h2>
            <p className="lede center">{error}</p>
            <div className="state-actions">
              <button
                type="button"
                className="btn btn-primary"
                onClick={() => {
                  setError(null)
                  clearResult()
                  navigate('/loading')
                }}
              >
                <span className="material-symbols-outlined">refresh</span>
                Try again
              </button>
              <button
                type="button"
                className="btn btn-ghost"
                onClick={() => navigate('/find')}
              >
                Edit preferences
              </button>
            </div>
          </div>
        ) : null}

        {!error && recommendations.length === 0 ? (
          <div className="state-card">
            <div className="state-icon">
              <span className="material-symbols-outlined">search_off</span>
            </div>
            <p className="section-kicker secondary">Refine criteria</p>
            <h2 className="headline">No matches found yet</h2>
            <p className="lede center">
              {result?.message ||
                'Try a wider area, another cuisine, or a lower minimum rating.'}
            </p>
            <button
              type="button"
              className="btn btn-primary"
              onClick={() => navigate('/find')}
            >
              Edit preferences
            </button>
          </div>
        ) : null}

        {!error && recommendations.length > 0 ? (
          <div className="results-layout">
            <div>
              <ol className="results-list">
                {recommendations.map((item, index) => {
                  const best = index === 0
                  return (
                    <li key={item.id || `${item.rank}-${item.name}`}>
                      <article
                        className={`result-card${selectedIndex === index ? ' is-selected' : ''}`}
                        style={{ animationDelay: `${Math.min(index * 40, 240)}ms` }}
                        tabIndex={0}
                        role="button"
                        aria-label={`View details for ${item.name}`}
                        onClick={() => setSelectedIndex(index)}
                        onKeyDown={(event) => {
                          if (event.key === 'Enter' || event.key === ' ') {
                            event.preventDefault()
                            setSelectedIndex(index)
                          }
                        }}
                      >
                        <div className="result-card-top">
                          <span className={`rank-badge${best ? ' best' : ''}`}>
                            {best ? '#1 Best Match' : `#${item.rank}`}
                          </span>
                        </div>
                        <h3>{item.name}</h3>
                        <p className="result-facts">
                          {item.cuisine || '—'} · {item.estimated_cost || '—'} budget
                        </p>
                        <div className="result-rating">
                          <span className="material-symbols-outlined filled">star</span>
                          {item.rating == null ? 'Unrated' : item.rating}
                        </div>
                        <div className="why-box">
                          <span className="material-symbols-outlined filled">auto_awesome</span>
                          <div>
                            <strong>Why this fits</strong>
                            <p>{item.explanation || ''}</p>
                          </div>
                        </div>
                      </article>
                    </li>
                  )
                })}
              </ol>
              <p className="meta-line">
                {[
                  result?.matched_count != null ? `${result.matched_count} matched` : null,
                  result?.candidate_count != null
                    ? `${result.candidate_count} shortlisted`
                    : null,
                  result?.model ? `model ${result.model}` : null,
                  result?.request_id
                    ? `request ${result.request_id.slice(0, 8)}`
                    : null,
                ]
                  .filter(Boolean)
                  .join(' · ')}
              </p>
            </div>

            {selected ? (
              <aside className="detail-panel">
                <div className="detail-card">
                  <div className="detail-head">
                    <span className="detail-label">
                      <span className="material-symbols-outlined">verified</span>
                      Detail
                    </span>
                    <span className="rank-tag">#{selected.rank}</span>
                  </div>
                  <h2>{selected.name}</h2>
                  <p className="muted">{prefs.location}</p>
                  <div className="detail-block">
                    <h3>Why this fits</h3>
                    <p>{selected.explanation || 'No explanation available.'}</p>
                  </div>
                  <dl className="detail-facts">
                    <div>
                      <dt>Cuisine</dt>
                      <dd>{selected.cuisine || '—'}</dd>
                    </div>
                    <div>
                      <dt>Cost</dt>
                      <dd>{selected.estimated_cost || '—'}</dd>
                    </div>
                    <div>
                      <dt>Rating</dt>
                      <dd>{selected.rating == null ? 'Unrated' : `${selected.rating}★`}</dd>
                    </div>
                    <div>
                      <dt>Location</dt>
                      <dd>{prefs.location}</dd>
                    </div>
                  </dl>
                </div>
              </aside>
            ) : null}
          </div>
        ) : null}
      </div>
    </section>
  )
}
