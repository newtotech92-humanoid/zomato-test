import { Link } from 'react-router-dom'

export function HomePage() {
  return (
    <section className="view is-active" aria-label="Home">
      <div className="hero">
        <div className="hero-glow hero-glow-a" aria-hidden="true" />
        <div className="hero-glow hero-glow-b" aria-hidden="true" />
        <div className="hero-grid">
          <div className="hero-copy">
            <div className="eyebrow-pill">
              <span className="dot" />
              Unfiltered neighborhood picks
            </div>
            <h1 className="display">
              Find a place you’ll <em>actually</em> like.
            </h1>
            <p className="lede">
              Tell us your area, budget, and cuisine — we’ll suggest restaurants
              that fit. Honest dining picks minus the promotional clutter.
            </p>
            <div className="hero-actions">
              <Link className="btn btn-primary" to="/find">
                Find restaurants
                <span className="material-symbols-outlined">arrow_forward</span>
              </Link>
              <a className="btn btn-ghost" href="#how">
                How it works
              </a>
            </div>
            <p className="hero-note">
              Covering verified neighborhood spots across Bengaluru
            </p>
          </div>

          <aside className="hero-card" aria-label="Guide highlight">
            <div className="hero-card-top">
              <span className="soft-chip">
                <span className="material-symbols-outlined filled">verified</span>
                Verified Guide
              </span>
              <span className="meta-caps">Bengaluru Curation</span>
            </div>
            <div className="hero-card-mid">
              <div className="icon-tile primary">
                <span className="material-symbols-outlined">restaurant</span>
              </div>
              <h2>Everyday Dining Guide</h2>
              <p>
                No sponsored ranks — honest neighborhood food discovery based on
                your preferences.
              </p>
            </div>
            <div className="hero-card-foot">
              <div className="stat-bubble">AI</div>
              <div>
                <strong>Preference-matched picks</strong>
                <span>Ranked with clear, plain-language reasons</span>
              </div>
            </div>
          </aside>
        </div>
      </div>

      <section className="section" id="how">
        <div className="section-head">
          <div>
            <p className="section-kicker secondary">How it works</p>
            <h2 className="headline">Built to spare you decision fatigue.</h2>
          </div>
          <p className="section-aside">
            Algorithms should work for your appetite and wallet, not for
            restaurant ad spend.
          </p>
        </div>
        <div className="pillar-grid">
          <article className="pillar-card">
            <div className="icon-tile soft-primary">
              <span className="material-symbols-outlined">format_quote</span>
            </div>
            <h3>Plain explanations</h3>
            <p>
              Clear 1–2 line reasons explaining why each restaurant fits your
              criteria — without marketing buzzwords.
            </p>
          </article>
          <article className="pillar-card">
            <div className="icon-tile soft-secondary">
              <span className="material-symbols-outlined">wallet</span>
            </div>
            <h3>Everyday budgets</h3>
            <p>
              From quick bites and wholesome thalis to cozy sit-downs. Reliable
              price bands you can plan around.
            </p>
          </article>
          <article className="pillar-card">
            <div className="icon-tile soft-tertiary">
              <span className="material-symbols-outlined">verified_user</span>
            </div>
            <h3>Match quality first</h3>
            <p>
              Ranked by how well each spot fits your location, budget, cuisine,
              and rating — not paid placements.
            </p>
          </article>
        </div>
      </section>

      <section className="section section-tint">
        <div className="section-head">
          <div>
            <p className="section-kicker primary">Sample picks</p>
            <h2 className="headline">What a Platewise recommendation looks like.</h2>
          </div>
          <Link className="text-link" to="/find">
            Explore local matches
            <span className="material-symbols-outlined">east</span>
          </Link>
        </div>
        <div className="spotlight-grid">
          <article className="spotlight-card">
            <div className="spotlight-media">
              <span className="soft-chip">South Indian · Quick Bite</span>
              <span className="rating-chip">
                <span className="material-symbols-outlined filled">star</span> 4.3
              </span>
              <div className="media-emblem soft-secondary">
                <span className="material-symbols-outlined">breakfast_dining</span>
              </div>
            </div>
            <div className="spotlight-body">
              <h3>Sri Raghavendra Bhavan</h3>
              <p className="muted">₹250 for two · Indiranagar</p>
              <blockquote>
                “Beloved local tiffin spot, crispy dosas and filter coffee in
                your budget.”
              </blockquote>
            </div>
          </article>
          <article className="spotlight-card">
            <div className="spotlight-media">
              <span className="soft-chip">Italian · Casual</span>
              <span className="rating-chip">
                <span className="material-symbols-outlined filled">star</span> 4.5
              </span>
              <div className="media-emblem soft-primary">
                <span className="material-symbols-outlined">local_pizza</span>
              </div>
            </div>
            <div className="spotlight-body">
              <h3>Trattoria Da Vito</h3>
              <p className="muted">₹950 for two · Defense Colony</p>
              <blockquote>
                “Fresh pasta and wood-fired pizza with relaxed seating.”
              </blockquote>
            </div>
          </article>
          <article className="spotlight-card">
            <div className="spotlight-media">
              <span className="soft-chip">Pan-Asian · Comfort</span>
              <span className="rating-chip">
                <span className="material-symbols-outlined filled">star</span> 4.2
              </span>
              <div className="media-emblem soft-tertiary">
                <span className="material-symbols-outlined">ramen_dining</span>
              </div>
            </div>
            <div className="spotlight-body">
              <h3>Chopstick Corner</h3>
              <p className="muted">₹450 for two · HAL 2nd Stage</p>
              <blockquote>
                “Generous chili garlic noodles, quick service, reliable
                neighborhood favorite.”
              </blockquote>
            </div>
          </article>
        </div>
      </section>

      <section className="section">
        <div className="cta-banner">
          <div>
            <p className="section-kicker secondary">Three simple questions</p>
            <h2 className="headline">Skip scrolling through endless reviews.</h2>
            <p className="lede narrow">
              Pick your area, budget, and cuisine. We’ll narrow it down and
              explain each pick in plain language.
            </p>
          </div>
          <Link className="btn btn-primary" to="/find">
            Start Quick Match
            <span className="material-symbols-outlined">restaurant_menu</span>
          </Link>
        </div>
      </section>
    </section>
  )
}
