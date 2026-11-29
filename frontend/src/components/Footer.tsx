import { Link } from 'react-router-dom'

export function Footer() {
  return (
    <footer className="site-footer">
      <div className="footer-inner">
        <p>
          <strong>Platewise</strong>
          <span> — Neighborhood picks &amp; honest eats</span>
        </p>
        <div className="footer-links">
          <a href="/#how">How it works</a>
          <Link to="/find">Find places</Link>
          <span>© 2026 Platewise</span>
        </div>
      </div>
    </footer>
  )
}
