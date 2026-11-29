import { useEffect, useMemo, useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import { fetchCuisines, fetchLocations } from '../api/client'
import { useRecommendation } from '../context/RecommendationContext'
import { titleCase } from '../lib/format'
import type { Budget, Preferences } from '../types'

const DEFAULT_LOCALITY = 'Indiranagar'
const FEATURED_CUISINES = [
  'south indian',
  'north indian',
  'italian',
  'chinese',
  'cafe',
  'fast food',
]

const EXTRA_OPTIONS = [
  { value: 'family-friendly', label: 'Family-friendly', icon: 'family_restroom' },
  { value: 'quick bite', label: 'Quick bite', icon: 'timer' },
  { value: 'outdoor seating', label: 'Outdoor seating', icon: 'deck' },
  { value: 'vegetarian', label: 'Vegetarian friendly', icon: 'eco' },
  { value: 'quiet', label: 'Quiet / Conversation', icon: 'volume_off' },
  { value: 'delivery', label: 'Delivery', icon: 'delivery_dining' },
] as const

export function FindPage() {
  const navigate = useNavigate()
  const { prefs, setPrefs, clearResult } = useRecommendation()

  const [locations, setLocations] = useState<string[]>([])
  const [cuisines, setCuisines] = useState<string[]>([])
  const [location, setLocation] = useState(prefs?.location ?? '')
  const [budget, setBudget] = useState<Budget>(prefs?.budget ?? 'medium')
  const [cuisine, setCuisine] = useState(prefs?.cuisine ?? '')
  const [minRating, setMinRating] = useState(prefs?.min_rating ?? 4)
  const [topK, setTopK] = useState(prefs?.top_k ?? 5)
  const [extras, setExtras] = useState<string[]>(prefs?.extras ?? [])
  const [error, setError] = useState('')

  useEffect(() => {
    let cancelled = false
    ;(async () => {
      const [locs, cuis] = await Promise.all([fetchLocations(), fetchCuisines()])
      if (cancelled) return

      const localities = locs.filter((item) => {
        const lower = item.trim().toLowerCase()
        return lower && lower !== 'bangalore' && lower !== 'bengaluru' && lower !== 'blr'
      })
      setLocations(localities)
      setCuisines(cuis.map((c) => c.toLowerCase()))

      setLocation((current) => {
        if (current) return current
        return localities.includes(DEFAULT_LOCALITY)
          ? DEFAULT_LOCALITY
          : localities[0] || ''
      })
    })()
    return () => {
      cancelled = true
    }
  }, [])

  const cuisineOptions = useMemo(() => {
    const picks = FEATURED_CUISINES.filter((c) => cuisines.includes(c))
    const more = cuisines.filter((c) => !FEATURED_CUISINES.includes(c)).slice(0, 4)
    return [...picks, ...more]
  }, [cuisines])

  function toggleExtra(value: string) {
    setExtras((prev) =>
      prev.includes(value) ? prev.filter((item) => item !== value) : [...prev, value],
    )
  }

  function onSubmit(event: FormEvent) {
    event.preventDefault()
    if (!location.trim()) {
      setError('Please pick a neighborhood or location to continue.')
      return
    }

    const next: Preferences = {
      location: location.trim(),
      budget,
      min_rating: minRating,
      top_k: topK,
      extras,
    }
    if (cuisine) next.cuisine = cuisine

    setError('')
    clearResult()
    setPrefs(next)
    navigate('/loading')
  }

  return (
    <section className="view is-active" aria-label="Find places">
      <div className="page">
        <div className="prefs-layout">
          <aside className="prefs-aside">
            <p className="section-kicker primary">Platewise match</p>
            <h1 className="headline">What are you in the mood for?</h1>
            <p className="lede">
              Choose your preferences and we’ll recommend neighborhood restaurants
              that fit — no sponsored junk.
            </p>
            <div className="aside-card">
              <p className="aside-card-label">
                <span className="material-symbols-outlined">auto_awesome</span>
                How our picks work
              </p>
              <p className="aside-quote">
                “We weigh rating, budget fit, and cuisine match — then explain each
                pick in simple words.”
              </p>
            </div>
            <div className="tip-card">
              <span className="material-symbols-outlined">verified_user</span>
              <div>
                <strong>Zero sponsored placements</strong>
                <p>Ranked by match quality from the Zomato catalog.</p>
              </div>
            </div>
          </aside>

          <form className="prefs-form" onSubmit={onSubmit} noValidate>
            {error ? (
              <div className="alert alert-error">
                <span className="material-symbols-outlined">error</span>
                <div>
                  <strong>Please review your preferences</strong>
                  <p>{error}</p>
                </div>
              </div>
            ) : null}

            <div className="field">
              <div className="field-head">
                <label htmlFor="location">
                  1. Neighborhood / City <span className="req">*</span>
                </label>
              </div>
              <div className="select-wrap">
                <span className="material-symbols-outlined field-icon">location_on</span>
                <select
                  id="location"
                  name="location"
                  required
                  value={location}
                  onChange={(e) => setLocation(e.target.value)}
                >
                  <option value="">Select a Bangalore locality</option>
                  {locations.map((item) => (
                    <option key={item} value={item}>
                      {item}
                    </option>
                  ))}
                </select>
                <span className="material-symbols-outlined field-chevron">expand_more</span>
              </div>
            </div>

            <div className="field">
              <div className="field-head">
                <span className="field-label">2. Target Budget</span>
                <span className="field-hint">Estimated for two</span>
              </div>
              <div className="segmented" role="radiogroup" aria-label="Budget">
                {(
                  [
                    ['low', 'Low', 'Under ₹400'],
                    ['medium', 'Medium', '₹400 – ₹1,200'],
                    ['high', 'High', '₹1,200+ for two'],
                  ] as const
                ).map(([value, label, hint]) => (
                  <label className="segment" key={value}>
                    <input
                      type="radio"
                      name="budget"
                      value={value}
                      checked={budget === value}
                      onChange={() => setBudget(value)}
                    />
                    <span>
                      <strong>{label}</strong>
                      <small>{hint}</small>
                    </span>
                  </label>
                ))}
              </div>
            </div>

            <div className="field">
              <div className="field-head">
                <span className="field-label">3. Cuisine Type</span>
                <span className="field-hint">Optional</span>
              </div>
              <div className="pill-row" aria-label="Cuisine">
                <button
                  type="button"
                  className={`pill${!cuisine ? ' is-active' : ''}`}
                  onClick={() => setCuisine('')}
                >
                  Any Cuisine
                </button>
                {cuisineOptions.map((item) => (
                  <button
                    key={item}
                    type="button"
                    className={`pill${cuisine === item ? ' is-active' : ''}`}
                    onClick={() => setCuisine(item)}
                  >
                    {titleCase(item)}
                  </button>
                ))}
              </div>
            </div>

            <div className="field-grid">
              <div className="field">
                <span className="field-label">4. Minimum Rating</span>
                <div className="mini-segmented" role="radiogroup" aria-label="Minimum rating">
                  {(
                    [
                      [0, 'Any'],
                      [3.5, '3.5+'],
                      [4.0, '4.0+ ★'],
                      [4.5, '4.5+'],
                    ] as const
                  ).map(([value, label]) => (
                    <label key={value}>
                      <input
                        type="radio"
                        name="min_rating"
                        value={value}
                        checked={minRating === value}
                        onChange={() => setMinRating(value)}
                      />
                      <span>{label}</span>
                    </label>
                  ))}
                </div>
              </div>
              <div className="field">
                <span className="field-label">5. Recommendations to Show</span>
                <div className="mini-segmented" role="radiogroup" aria-label="Result count">
                  {[3, 5, 7, 10].map((value) => (
                    <label key={value}>
                      <input
                        type="radio"
                        name="top_k"
                        value={value}
                        checked={topK === value}
                        onChange={() => setTopK(value)}
                      />
                      <span>{value}</span>
                    </label>
                  ))}
                </div>
              </div>
            </div>

            <div className="field">
              <div className="field-head">
                <span className="field-label">6. Extra Practical Needs</span>
                <span className="field-hint">Tap to apply</span>
              </div>
              <div className="tag-grid">
                {EXTRA_OPTIONS.map((option) => (
                  <label className="tag-check" key={option.value}>
                    <input
                      type="checkbox"
                      checked={extras.includes(option.value)}
                      onChange={() => toggleExtra(option.value)}
                    />
                    <span className="material-symbols-outlined">{option.icon}</span>
                    {option.label}
                  </label>
                ))}
              </div>
            </div>

            <div className="form-footer">
              <p className="form-foot-note">
                <span className="material-symbols-outlined">check_circle</span>
                Uses real Zomato restaurant data + AI ranking
              </p>
              <button className="btn btn-primary" type="submit">
                Get recommendations
                <span className="material-symbols-outlined">arrow_forward</span>
              </button>
            </div>
          </form>
        </div>
      </div>
    </section>
  )
}
