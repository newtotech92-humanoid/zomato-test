import { NavLink, useLocation } from 'react-router-dom'

type HeaderProps = {
  locationLabel?: string
}

export function Header({ locationLabel = 'Bengaluru' }: HeaderProps) {
  const { pathname } = useLocation()
  const findActive = pathname === '/find' || pathname === '/loading' || pathname === '/results'

  return (
    <header className="site-header">
      <div className="header-inner">
        <NavLink className="brand-link" to="/">
          <span className="brand-mark" aria-hidden="true">
            <span className="material-symbols-outlined">restaurant</span>
          </span>
          <span className="brand-text">
            <span className="brand-name">Platewise</span>
            <span className="brand-tag">Everyday Dining Guide</span>
          </span>
        </NavLink>

        <nav className="main-nav" aria-label="Primary">
          <NavLink
            to="/"
            className={({ isActive }) => `nav-pill${isActive ? ' is-active' : ''}`}
            end
          >
            Home
          </NavLink>
          <NavLink
            to="/find"
            className={() => `nav-pill${findActive ? ' is-active' : ''}`}
          >
            Find Places
          </NavLink>
          <a className="nav-pill" href="/#how">
            How It Works
          </a>
        </nav>

        <div className="header-actions">
          <div className="location-chip">
            <span className="material-symbols-outlined">location_on</span>
            <span>{locationLabel}</span>
          </div>
        </div>
      </div>
    </header>
  )
}
